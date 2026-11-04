"""Synthetic camera + pole with known positions. The scene is built by PROJECTING world points into the
image with an independent rotation-matrix camera (not the pixel_to_ray formula), so a shared error cannot
pass. Ground-plane and triangulation must recover the pole within 0.1 m.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from src.geolocation.camera import pixel_to_ray
from src.geolocation.ground_plane import ground_range, locate
from src.geolocation.triangulation import triangulate

W = H = 640
FOV = 90.0
CAM_H = 2.5


def project(world_enu, cam_enu, heading_deg, pitch_deg, w=W, h=H, fov=FOV):
    """World ENU (east, north, up) -> pixel (u, v) via explicit rotation matrices."""
    f = (w / 2) / math.tan(math.radians(fov / 2))
    hd, pt = math.radians(heading_deg), math.radians(pitch_deg)
    fwd = np.array([math.sin(hd) * math.cos(pt), math.cos(hd) * math.cos(pt), math.sin(pt)])
    right = np.array([math.cos(hd), -math.sin(hd), 0.0])
    up = np.cross(right, fwd)
    d = np.asarray(world_enu, float) - np.asarray(cam_enu, float)
    xc, yc, zc = d @ right, d @ up, d @ fwd
    assert zc > 0, "point behind camera"
    return w / 2 + f * xc / zc, h / 2 - f * yc / zc


def angle_to(cam, pt):
    dx, dy, dz = np.asarray(pt) - np.asarray(cam)
    return math.degrees(math.atan2(dx, dy)) % 360, math.degrees(math.atan2(dz, math.hypot(dx, dy)))


@pytest.mark.parametrize("heading,pitch,pole", [
    (45.0, 10.0, (8.0, 12.0)),      # off-centre column, pitched camera
    (135.0, 10.0, (14.0, -6.0)),
    (300.0, 10.0, (-15.0, 9.0)),
    (10.0, 0.0, (2.0, 20.0)),
    (225.0, 15.0, (-6.0, -7.5)),
])
def test_pixel_to_ray_matches_independent_projection(heading, pitch, pole):
    cam = (0.0, 0.0, CAM_H)
    for z in (0.0, 4.0, 9.0):
        world = (pole[0], pole[1], z)
        u, v = project(world, cam, heading, pitch)
        az, el = pixel_to_ray(u, v, W, H, FOV, pitch, heading)
        az_true, el_true = angle_to(cam, world)
        assert abs(((az - az_true + 180) % 360) - 180) < 1e-6
        assert abs(el - el_true) < 1e-6


def test_shortcut_formula_is_wrong_off_centre():
    """Documents why the shortcut is banned: at an image edge it is off by degrees."""
    cam, heading, pitch = (0.0, 0.0, CAM_H), 0.0, 10.0
    world = (16.0, 18.0, 0.0)
    u, v = project(world, cam, heading, pitch)
    _, el = pixel_to_ray(u, v, W, H, FOV, pitch, heading)
    f = (W / 2) / math.tan(math.radians(FOV / 2))
    shortcut = pitch + math.degrees(math.atan((H / 2 - v) / f))
    assert abs(shortcut - el) > 1.0


@pytest.mark.parametrize("heading,pole", [(45.0, (8.0, 12.0)), (135.0, (14.0, -6.0)), (300.0, (-15.0, 9.0))])
def test_ground_plane_recovers_pole(heading, pole):
    cam = (500.0, 1000.0, CAM_H)
    world = (cam[0] + pole[0], cam[1] + pole[1], 0.0)
    u, v = project(world, cam, heading, 10.0)
    az, el = pixel_to_ray(u, v, W, H, FOV, 10.0, heading)
    r = ground_range(el, CAM_H, min_depression_deg=2.0, max_range_m=30.0)
    assert r is not None
    x, y = locate(cam[:2], az, r)
    assert math.hypot(x - world[0], y - world[1]) < 0.1


def test_ground_plane_rejects_above_horizon_and_far():
    assert ground_range(1.0, CAM_H, 2.0, 30.0) is None
    assert ground_range(-1.0, CAM_H, 2.0, 30.0) is None
    assert ground_range(-3.0, CAM_H, 2.0, 30.0) is None   # ~47 m > 30


def _obs_from_cams(pole_xy, cams, pole_base_z=0.0, cam_h=CAM_H, heading_offset=0.0):
    rows = []
    for i, (cx, cy) in enumerate(cams):
        az_true, _ = angle_to((cx, cy, cam_h), (pole_xy[0], pole_xy[1], pole_base_z))
        heading = (az_true + heading_offset) % 360
        u, v = project((pole_xy[0], pole_xy[1], pole_base_z), (cx, cy, cam_h), heading, 10.0)
        az, el = pixel_to_ray(u, v, W, H, FOV, 10.0, heading)
        r = ground_range(el, CAM_H, 2.0, 30.0)  # assumed height may be wrong on purpose
        gx, gy = locate((cx, cy), az, r) if r else (np.nan, np.nan)
        rows.append({"pano_id": f"p{i}", "cam_x": cx, "cam_y": cy, "azimuth_deg": az, "pole_score": 0.5,
                     "gp_x": gx, "gp_y": gy})
    return pd.DataFrame(rows)


TRI_CFG = {"triangulation": {"max_baseline_m": 40, "min_ray_angle_deg": 5, "ray_gap_m": 2.0}}


def test_triangulation_recovers_pole_on_slope():
    """Pole base 1.5 m below the road at the cameras: ground-plane is biased, triangulation is exact."""
    pole = (1008.0, 2006.0)
    cams = [(1000.0, 1990.0), (1000.0, 2000.0), (1000.0, 2010.0), (1000.0, 2020.0)]
    obs = _obs_from_cams(pole, cams, pole_base_z=-1.5, heading_offset=20.0)
    out = triangulate(obs, TRI_CFG, max_range_m=30.0)
    assert (out.method == "triangulation").all()
    err = np.hypot(out.x - pole[0], out.y - pole[1])
    assert err.max() < 0.1
    gp_err = np.nanmax(np.hypot(obs.gp_x - pole[0], obs.gp_y - pole[1]))
    assert gp_err > 1.0   # proves the slope actually breaks the baseline


def test_triangulation_two_poles_kept_apart_and_single_view_fallback():
    p1, p2 = (1008.0, 2006.0), (1009.0, 2040.0)
    cams = [(1000.0, 1995.0), (1000.0, 2005.0), (1000.0, 2015.0)]
    o1 = _obs_from_cams(p1, cams)
    o2 = _obs_from_cams(p2, [(1000.0, 2030.0), (1000.0, 2045.0)])
    o2["pano_id"] = ["q0", "q1"]
    lone = _obs_from_cams((1050.0, 2100.0), [(1040.0, 2095.0)])
    lone["pano_id"] = ["z0"]
    obs = pd.concat([o1, o2, lone], ignore_index=True)
    out = triangulate(obs, TRI_CFG, max_range_m=30.0)
    a = out.iloc[:3]
    b = out.iloc[3:5]
    assert np.hypot(a.x - p1[0], a.y - p1[1]).max() < 0.1
    assert np.hypot(b.x - p2[0], b.y - p2[1]).max() < 0.1
    assert a.tri_group.nunique() == 1 and b.tri_group.nunique() == 1 and a.tri_group.iloc[0] != b.tri_group.iloc[0]
    assert out.iloc[5].method == "ground_plane"
    assert math.hypot(out.iloc[5].x - 1050.0, out.iloc[5].y - 2100.0) < 0.1


def test_triangulation_rejects_near_parallel_rays():
    pole = (1020.0, 2000.0)
    cams = [(1000.0, 2000.0), (1000.0, 2001.0)]   # ~2.9 deg apart < 5
    obs = _obs_from_cams(pole, cams)
    out = triangulate(obs, TRI_CFG, max_range_m=30.0)
    assert (out.method == "ground_plane").all()
