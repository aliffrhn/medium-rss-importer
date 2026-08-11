# Security policy

## Supported versions

Security fixes are applied to the latest release on the default branch.

## Reporting a vulnerability

Please do not open a public issue for an unpatched vulnerability. Use GitHub's private vulnerability reporting feature in the repository's **Security** tab. If private reporting is unavailable, contact the repository owner privately through the contact method on their GitHub profile.

Include the affected version, reproduction steps, impact, and any suggested mitigation. Please allow reasonable time for investigation before public disclosure.

## Content safety

The importer sanitizes Medium feed HTML before writing it, including removal of scripts, inline event handlers, iframes, and unsafe URL schemes. Applications should still serve generated files with appropriate security headers and should not assume content from modified or non-Medium feeds is trusted.

