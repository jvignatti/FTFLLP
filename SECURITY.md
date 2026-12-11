# Security and publication

Do not commit real credentials, private diagnostics, raw imagery, human labels, unredacted AI logs, or security scan reports. Automated refinement commits remain local until the owner has reviewed the full diff and approved publication. The CLI's explicit --push option should only be used after reviewing its approved experiment output; the staged-content guard is a defense in depth, not a comprehensive secret scanner.

Before publishing, run the project's tests, a maintained secret scanner across all reachable Git history (including archive tags), and pip-audit against the actual environment. Enable GitHub secret scanning, push protection and Dependabot alerts in repository settings. Use dedicated, restricted provider keys and database roles; configure billing quotas. Rotate credentials if historical exposure is confirmed. Removing files from the current branch does not erase history.

The review server is loopback-only. It requires a per-start access link; treat that link as sensitive, do not share it or publish the server through a tunnel. The map uses external tile providers, which receive tile requests; do not use it with confidential locations without appropriate permission.

The historical workstation report was minimized in the current branch. Its earlier versions may remain accessible. Review history separately before considering history rewriting; preserve necessary research lineage.
