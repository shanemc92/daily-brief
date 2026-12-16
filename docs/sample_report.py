#!/usr/bin/env python3
"""Write a sample edition built from made-up stories, using the real report renderer.

    python docs/sample_report.py sample.html

It is what docs/screenshot.png shows: open the file in a browser at about 1200 px wide and
screenshot the page. Every outlet, product and headline here is invented.
"""
import base64
import os
import sys
from datetime import datetime, timedelta, timezone

os.environ.setdefault("TZ", "UTC")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import digest  # noqa: E402

digest.MAX_TIPS = 3   # three tips fill the row of the screenshot

NOW = datetime(2026, 12, 9, 8, 0, tzinfo=timezone.utc)   # the day after Patch Tuesday, so the banner shows
EX = "https://example.com/"


def row(n, ago_h, source, section, title, summary, score, kind="news", also=(), critical=False, priority=False, epss=()):
    return dict(id=str(n), title=title, link=f"{EX}story-{n}", source=source, section=section, score=score,
                kind=kind, summary=summary, published=(NOW - timedelta(hours=ago_h)).isoformat(),
                critical=critical, priority=priority, epss=list(epss),
                also=[dict(source=s, link=f"{EX}story-{n}-{i}", title=t) for i, (s, t) in enumerate(also)],
                n_sources=1 + len(also))


ROWS = [
    row(1, 3, "Example Security Weekly", "Vulnerabilities",
        "Attackers are exploiting a critical Acme VPN flaw to take over gateways, patches out now",
        "A remote code execution bug in Acme VPN gateways (CVE-2026-0001) is being used in the wild. Acme has shipped "
        "fixed firmware and says unpatched devices exposed to the internet should be treated as compromised. The flaw "
        "needs no login, and scanning for vulnerable gateways started within hours of the first public write-up. "
        "Administrators are told to patch, rotate every credential the gateway could see and check the logs for new "
        "admin accounts or unexpected outbound connections from the device.", 5,
        also=[("Sample Daily", "Acme VPN zero-day hits thousands of gateways"),
              ("The Demo Register", "Acme patches VPN hole already under attack"),
              ("Mock Advisory Centre", "Advisory: Acme VPN remote code execution")], critical=True, priority=True,
        epss=[("CVE-2026-0001", 0.97, 0.99)]),
    row(2, 5, "Sample Daily", "Security News",
        "Ransomware crew leaks stolen files from a regional hospital group",
        "The Northwind Health group confirmed a breach and says emergency services are running on paper while systems "
        "are restored.", 4, also=[("Example Security Weekly", "Northwind Health breach: what we know")]),
    row(3, 7, "Mock Advisory Centre", "Microsoft and Cloud",
        "Contoso cloud outage knocks out sign-ins in two regions for three hours",
        "Administrators could not reach the admin portal while a failed config rollout was reverted.", 4,
        also=[("The Demo Register", "Contoso sign-in outage traced to bad rollout")]),
    row(4, 9, "The Demo Register", "Tech News", "Open source browser project adopts a memory-safe parser",
        "The rewrite removes a whole class of bugs that account for most of the project's security fixes.", 3),
    row(5, 4, "Sample Daily", "Homelab", "Self-hosted photo app 3.0 adds shared albums and a faster importer",
        "The release also changes the default storage layout, so read the upgrade notes before pulling the image.", 3),
    row(6, 12, "Example Security Weekly", "Vulnerabilities", "Fortress firewall fixes an authentication bypass",
        "Administrators of the management interface (CVE-2026-0002) should upgrade to the latest branch release.", 4,
        also=[("Mock Advisory Centre", "Fortress advisory FS-2026-14")], epss=[("CVE-2026-0002", 0.31, 0.95)]),
    row(7, 6, "Mock Advisory Centre", "Security News", "Phishing kit abuses calendar invites to dodge mail filters",
        "Researchers describe a campaign that hides links inside event descriptions rather than the message body.", 3),
    row(8, 14, "The Demo Register", "Microsoft and Cloud", "New licensing tier changes what admins can audit",
        "The change moves several log categories behind a premium plan from next quarter.", 3),
    row(9, 10, "Sample Daily", "Tech News", "Local language models now run usefully on a mini PC, review finds",
        "A three billion parameter model answered most test prompts in under two seconds on a four-core CPU.", 2),
    row(10, 16, "Example Security Weekly", "Homelab", "Reverse proxy 4.0 release candidate drops legacy config format",
        "Migration tooling ships alongside the release candidate.", 2),
    row(11, 8, "Example Admin Blog", "Homelab", "How to harden SSH on a Raspberry Pi backup server",
        "Disable password logins, enable key-only access and limit which accounts may connect, in four settings.", 4,
        kind="tip"),
    row(12, 11, "Example Admin Blog", "Microsoft and Cloud", "New setting lets admins require passkeys for sign-in",
        "Now available in the admin centre: enable the policy per group and check the sign-in report afterwards.", 3,
        kind="tip"),
    row(13, 13, "Mock Advisory Centre", "Vulnerabilities", "Mail gateway bug lets unauthenticated users read queued messages",
        "A path traversal flaw (CVE-2026-0003) in the Postbox appliance exposes the message queue. A fixed build is out and "
        "there are no reports of attacks yet.", 3, epss=[("CVE-2026-0003", 0.12, 0.88)]),
    row(14, 17, "Sample Daily", "Vulnerabilities", "Printer driver flaw gives local users SYSTEM rights",
        "The privilege escalation (CVE-2026-0004) affects the driver bundled with several office printers. Updating the "
        "driver package fixes it.", 3, also=[("The Demo Register", "Print driver bug hands over admin rights")]),
    row(15, 15, "The Demo Register", "Security News", "Bank warns customers about a wave of fake delivery texts",
        "The messages link to a lookalike site that asks for card details and a one-time code.", 3),
    row(16, 18, "Sample Daily", "Security News", "Government agency publishes guidance on securing remote access",
        "The document recommends phishing-resistant sign-in, patching edge devices within days and logging every admin session.",
        3, also=[("Mock Advisory Centre", "New remote access guidance: the short version")]),
    row(17, 19, "Example Security Weekly", "Microsoft and Cloud", "Conditional access gains a report-only view for new policies",
        "Admins can now see what a policy would have blocked before turning it on.", 2),
    row(18, 20, "Sample Daily", "Tech News", "Chipmaker details its next low-power laptop processor",
        "The company promises longer battery life and a faster built-in AI accelerator, with machines due next spring.", 2),
    row(19, 21, "The Demo Register", "Homelab", "Home server distribution adds a one-click backup restore",
        "The update also ships a newer kernel and fixes a long-standing disk spin-down bug.", 2),
    row(20, 22, "Example Admin Blog", "Security News", "How to turn on automatic security updates for a gateway appliance",
        "Enable the scheduled update channel, set a maintenance window and send the result to your alert mailbox.", 3,
        kind="tip"),
]

HIGHLIGHTS = [
    dict(source="Darknet Diaries", title="185: The Sample Heist", link=EX + "podcast-1",
         published=(NOW - timedelta(hours=20)).isoformat()),
    dict(source="Risky Business Features", title="A conversation about patching edge devices", link=EX + "podcast-2",
         published=(NOW - timedelta(hours=30)).isoformat()),
]


# Invented sample content (no third-party text in the README screenshot)
JOKE = dict(setup="The new sysadmin asked why the server room had no windows.\nHis manager explained they were removed years ago.",
            punch="\"Too many unpatched Windows.\"", link=EX + "joke", source="jokes.example")
WORD = dict(word="exemplar", pron="[ig-zem-plahr]", pos="noun", definition="a typical or ideal example of something",
            example="The report was an exemplar of clear incident writing.",
            explanation="An exemplar is a model worth copying: the example other examples are measured against.",
            link=EX + "word", source="words.example")


def comic():
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "sample_comic.png"), "rb") as f:
        src = "data:image/png;base64," + base64.b64encode(f.read()).decode()
    return dict(title="Read the advisory", link=EX + "comic", alt="Two stick figures", src=src,
                hover="Sample comic, drawn for this README. A real feed supplies its own title and hover text.")

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "sample.html"
    sections = ["Vulnerabilities", "Security News", "Microsoft and Cloud", "Tech News", "Homelab"]
    page, count, lead = digest.render(ROWS, 187, "2026-12-09-0800", sections, 26, NOW.astimezone(digest.TZ), HIGHLIGHTS, comic(),
                                 digest.light_relief(NOW.date(), joke=JOKE), WORD, digest.patch_note(NOW.date()), number=42)
    with open(out, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"wrote {out}: {count} stories, lead: {lead}")
