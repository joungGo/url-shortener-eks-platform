#!/usr/bin/env python3
"""보호 룰셋 대조(ops-agent 설계 결정 5, 2단계-6). 화면에서 만든 룰셋이 ops/rulesets/ 기준 JSON과 같은지 본다.

룰셋은 사람이 GitHub 화면에서 만들고(API로 보호 설정을 바꾸지 않음) 이 도구는 읽기만 한다.
비교: target·enforcement·conditions·rules·bypass_actors(순서 무시). 이름은 비교하지 않는다(브랜치마다 다름).

  python3 ops/checks/ruleset_compare.py --branch main        # 그 브랜치 기준 JSON 2개와 저장소 룰셋 대조
환경: GITHUB_TOKEN(읽기, 없으면 익명), GITHUB_REPOSITORY(기본 url-shortener-platform/url-shortener-eks-platform).
같으면 exit 0, 다르거나 못 찾으면 차이를 쓰고 exit 1.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gh  # noqa: E402

RULESETS = Path(__file__).resolve().parents[2] / "ops" / "rulesets"
KINDS = ("ops-main", "ops-lock")
FIELDS = ("target", "enforcement", "conditions", "rules", "bypass_actors")


def norm(rs: Dict[str, Any]) -> Dict[str, Any]:
    out = {k: rs.get(k) for k in FIELDS}
    out["bypass_actors"] = sorted(rs.get("bypass_actors") or [], key=lambda a: (a.get("actor_type"), a.get("actor_id")))
    return out


def diff(ref: Dict[str, Any], api: Dict[str, Any]) -> List[str]:
    a, b = norm(ref), norm(api)
    return [f"{k}: 기준 {json.dumps(a[k], ensure_ascii=False)} / 실제 {json.dumps(b[k], ensure_ascii=False)}"
            for k in FIELDS if a[k] != b[k]]


def compare_branch(branch: str, repo: str, get: Callable[[str], Any] = gh.get) -> List[str]:
    """그 브랜치의 기준 JSON마다 같은 브랜치를 대상으로 하는 룰셋 중 하나와 같아야 한다. 차이 목록(비면 같음)."""
    refs = {k: json.loads((RULESETS / f"{k}.{branch}.json").read_text(encoding="utf-8")) for k in KINDS}
    found = []
    for s in get(f"/repos/{repo}/rulesets?per_page=100") or []:
        full = get(f"/repos/{repo}/rulesets/{s['id']}")
        if f"refs/heads/{branch}" in (((full.get("conditions") or {}).get("ref_name") or {}).get("include") or []):
            found.append(full)
    out = []
    for kind, ref in refs.items():
        same = [f for f in found if not diff(ref, f)]
        if same:
            print(f"✅ {kind}.{branch}.json = 룰셋 {same[0].get('id')}({same[0].get('name')})")
            continue
        out.append(f"❌ {kind}.{branch}.json과 같은 룰셋 없음")
        for f in found:
            out += [f"   룰셋 {f.get('id')}({f.get('name')}) {d}" for d in diff(ref, f)]
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--branch", required=True, choices=("main", "lock-test"))
    a = ap.parse_args()
    repo = os.environ.get("GITHUB_REPOSITORY", "url-shortener-platform/url-shortener-eks-platform")
    problems = compare_branch(a.branch, repo)
    for p in problems:
        print(p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
