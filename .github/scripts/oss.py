"""Build the open-source contributions card and README lists.

Searches GitHub for pull requests authored by OWNER in repositories they do
not own, then writes assets/oss-card.svg and rewrites the README block between
<!-- OSS:START --> and <!-- OSS:END -->. Runs in GitHub Actions with
GITHUB_TOKEN; public data only.
"""
import json
import os
import re
import urllib.parse
import urllib.request
from collections import defaultdict
from html import escape

OWNER = os.environ.get("OWNER", "Chetansahney")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
EXCLUDE = {"baranylcn/ronnyx"}  # small personal repos left out of the showcase

# GitHub owner -> name shown, best known first. Anyone else goes under "Also merged in".
ORGS = {
    "kubernetes-client": "Kubernetes",
    "microsoft": "Microsoft",
    "googleapis": "Google", "google": "Google", "google-deepmind": "Google",
    "aws": "AWS", "awslabs": "AWS", "boto": "AWS", "aws-cloudformation": "AWS", "aws-powertools": "AWS",
    "meta": "Meta", "react": "Meta",
    "apache": "Apache",
    "Netflix": "Netflix",
    "uber": "Uber",
    "NVIDIA": "NVIDIA",
    "redis": "Redis",
    "python": "CPython",
    "pytorch": "PyTorch",
    "pandas-dev": "pandas",
    "scipy": "SciPy",
    "lance-format": "Lance",
    "statsmodels": "statsmodels",
    "sktime": "sktime",
    "pymc-devs": "PyMC",
    "scikit-learn-contrib": "scikit-learn-contrib",
    "spotify": "Spotify", "slackapi": "Slack", "twilio": "Twilio", "tableau": "Tableau",
    "ClickHouse": "ClickHouse", "sveltejs": "Svelte", "ant-design": "Ant Design",
    "ray-project": "Ray", "openvinotoolkit": "OpenVINO", "jenkinsci": "Jenkins", "ceph": "Ceph",
}

# Listed first for an organisation; the rest follow, newest first.
HIGHLIGHTS = {
    "kubernetes-client/python/pull/2902",
    "microsoft/garnet/pull/2528",
    "awslabs/llrt/pull/2033",
    "apache/iceberg-python/pull/5066",
    "Netflix/sureal/pull/71",
    "pandas-dev/pandas/pull/72501",
    "lance-format/lance/pull/11875",
    "statsmodels/statsmodels/pull/10276",
}


def search(query):
    items, page = [], 1
    while True:
        url = "https://api.github.com/search/issues?" + urllib.parse.urlencode(
            {"q": query, "per_page": 100, "page": page, "sort": "created", "order": "desc"}
        )
        req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
        if TOKEN:
            req.add_header("Authorization", f"Bearer {TOKEN}")
        with urllib.request.urlopen(req) as r:
            data = json.load(r)
        items += data["items"]
        if len(items) >= data["total_count"] or not data["items"] or page >= 10:
            return items
        page += 1


def by_org(items):
    """{display name: {repo: [pr, ...]}} for known organisations, in ORGS order,
    plus {repo: [pr, ...]} for everything else."""
    known, other = {}, defaultdict(list)
    for it in items:
        repo = it["repository_url"].split("/repos/")[1]
        if repo in EXCLUDE:
            continue
        name = ORGS.get(repo.split("/")[0])
        if name:
            known.setdefault(name, defaultdict(list))[repo].append(it)
        else:
            other[repo].append(it)
    order = list(dict.fromkeys(ORGS.values()))
    return {n: known[n] for n in order if n in known}, dict(sorted(other.items(), key=lambda kv: -len(kv[1])))


def count(repos):
    return sum(len(prs) for prs in repos.values())


def clean(title):
    """Drop prefixes such as "[BUG]", "fix(python):" or "#1299:"."""
    title = re.sub(r"^(\[[^\]]+\]\s*|#\d+:\s*|(BUG|FIX|fix|feat|test)(\([^)]*\))?:\s*)+", "", title)
    if re.match(r"[a-z]+ ", title):  # a plain word, not an identifier like infer_freq
        title = title[0].upper() + title[1:]
    return title.replace("|", r"\|")


def label(repo):
    """Repository name; with its owner where the name alone says too little."""
    return repo if repo.endswith("/python") else repo.split("/")[1]


def link(repos, state):
    query = " ".join(["is:pr", f"is:{state}", f"author:{OWNER}", *(f"repo:{r}" for r in repos)])
    return "https://github.com/search?" + urllib.parse.urlencode({"type": "pullrequests", "q": query})


def card(merged, projects):
    w, top, row_h = 820, 128, 34
    h = top + row_h * len(merged) + 14
    most = max((count(r) for r in merged.values()), default=1)
    bar_x, bar_w = 330, 410
    palette = ["#bb9af7", "#7aa2f7", "#7dcfff", "#73daca", "#9ece6a", "#e0af68", "#ff9e64", "#f7768e"]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        'font-family="Segoe UI, Ubuntu, Helvetica, Arial, sans-serif">',
        "<style>g{animation:f .5s ease both}.bar{transform-box:fill-box;transform-origin:left;"
        "animation:grow 1s cubic-bezier(.2,.8,.2,1) both}@keyframes f{from{opacity:0}}"
        "@keyframes grow{from{transform:scaleX(0)}}"
        "@media (prefers-reduced-motion:reduce){g,.bar{animation:none}}</style>",
        '<defs><linearGradient id="t" x1="0" x2="1"><stop offset="0" stop-color="#bb9af7"/>'
        '<stop offset="1" stop-color="#7aa2f7"/></linearGradient></defs>',
        f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="14" fill="#1a1b27" stroke="#2f334d"/>',
        '<text x="32" y="48" font-size="22" font-weight="700" fill="url(#t)">Merged pull requests</text>',
        f'<text x="32" y="78" font-size="14" fill="#a9b1d6">Fixes merged upstream in '
        f'<tspan fill="#c0caf5" font-weight="700">{projects}</tspan> open-source projects</text>',
        f'<line x1="32" y1="98" x2="{w-32}" y2="98" stroke="#2f334d"/>',
    ]
    # Most merged first; the sort is stable, so ties stay in ORGS order
    rows = sorted(merged.items(), key=lambda kv: -count(kv[1]))
    for i, (name, repos) in enumerate(rows):
        y, n = top + i * row_h, count(repos)
        note = f"{len(repos)} projects" if len(repos) > 1 else label(next(iter(repos)))
        note = "" if note.lower() == name.lower() else note
        parts += [
            f'<g style="animation-delay:{0.06*i:.2f}s">',
            f'<text x="32" y="{y+5}" font-size="14" font-weight="600" fill="#c0caf5">{escape(name)}'
            f'<tspan dx="8" font-size="11" font-weight="400" fill="#7982a9">{escape(note)}</tspan></text>',
            f'<rect x="{bar_x}" y="{y-7}" width="{bar_w}" height="14" rx="7" fill="#24283b"/>',
            f'<rect class="bar" style="animation-delay:{0.06*i+0.15:.2f}s" x="{bar_x}" y="{y-7}" width="{max(14, bar_w * n / most):.1f}" height="14" rx="7" fill="{palette[i % len(palette)]}"/>',
            f'<text x="{w-32}" y="{y+5}" font-size="13" text-anchor="end" fill="#a9b1d6">{n}</text>',
            "</g>",
        ]
    return "\n".join(parts + ["</svg>"]) + "\n"


def section(name, repos, owner):
    """A click-to-expand list of every merged pull request of an organisation."""
    prs = [(repo, pr) for repo, items in repos.items() for pr in items]
    prs.sort(key=lambda x: x[1]["created_at"], reverse=True)
    prs.sort(key=lambda x: x[1]["html_url"].split("github.com/")[1] not in HIGHLIGHTS)
    projects = " · ".join(label(r) for r in sorted(repos, key=lambda r: -len(repos[r])))
    projects = "" if projects.lower() == name.lower() else f" · <i>{projects}</i>"
    lines = [
        "<details>",
        f'<summary><img src="https://github.com/{owner}.png?size=40" width="20" height="20" align="top" alt="" />'
        f"&nbsp; <b>{name}</b> · {len(prs)} merged{projects}</summary>",
        "",
    ]
    for repo, pr in prs:
        prefix = f"**{label(repo)}**: " if len(repos) > 1 else ""
        lines.append(f"- {prefix}[{clean(pr['title'])}]({pr['html_url']})")
    return lines + ["", "</details>", ""]


def sections(merged, other, review):
    lines = []
    for name, repos in merged.items():
        lines += section(name, repos, next(iter(repos)).split("/")[0])
    if other:
        lines += ["**Also merged in:** " + " · ".join(f"[{r.split('/')[1]}]({link([r], 'merged')})" for r in other), ""]
    if review:
        lines += ["**In review:** " + " · ".join(f"[{n}]({link(r, 'open')})" for n, r in review.items())]
    return "\n".join(lines).rstrip()


def main():
    base = f"is:pr author:{OWNER} -user:{OWNER} archived:false"
    merged, other = by_org(search(base + " is:merged"))
    review, _ = by_org(search(base + " is:open"))
    # Organisations that already have a row don't need repeating
    review = {n: r for n, r in review.items() if n not in merged}
    projects = sum(len(r) for r in merged.values()) + len(other)
    os.makedirs("assets", exist_ok=True)
    with open("assets/oss-card.svg", "w", encoding="utf-8", newline="\n") as f:
        f.write(card(merged, projects))
    with open("README.md", encoding="utf-8") as f:
        readme = f.read()
    block = f"<!-- OSS:START -->\n\n{sections(merged, other, review)}\n\n<!-- OSS:END -->"
    readme, n = re.subn(r"<!-- OSS:START -->.*?<!-- OSS:END -->", lambda _: block, readme, flags=re.S)
    if n != 1:
        raise SystemExit("README.md needs exactly one OSS:START / OSS:END block")
    with open("README.md", "w", encoding="utf-8", newline="\n") as f:
        f.write(readme)
    print(f"{sum(map(count, merged.values()))} merged in {len(merged)} organisations, {projects} projects")


if __name__ == "__main__":
    main()
