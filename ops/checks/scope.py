#!/usr/bin/env python3
"""ops-scope: PR의 작성자·base·바뀐 경로를 카탈로그 범위와 대조한다(설계 G1).

pull_request에서 base.sha 쪽 코드로 돌고, PR 코드는 받지도 실행하지도 않는다(파일 목록만 API로 읽음).
규칙 S1 작성자, S2 base, S3 허용 경로, S4 금지 경로, S5 삭제·이름 변경, S6 운영 반영 PR.
사람이 연 PR은 범위 검사를 하지 않고 통과시킨다(CODEOWNERS 승인으로 다룸, 결정 5 규칙 ①: 자동 병합은 AI App PR만).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog as c  # noqa: E402

Finding = Dict[str, Any]


def judge(cat: Dict[str, Any], pr: Dict[str, Any], files: List[Dict[str, Any]]) -> Tuple[str, List[Finding]]:
    """돌려줌: (종류, 거절 목록). 종류는 app(AI App PR)·human(사람 PR)."""
    sc = cat["scope"]
    login = ((pr.get("user") or {}).get("login") or "")
    base = ((pr.get("base") or {}).get("ref") or "")
    head = ((pr.get("head") or {}).get("ref") or "")
    head_repo = (((pr.get("head") or {}).get("repo") or {}).get("full_name") or "")
    base_repo = (((pr.get("base") or {}).get("repo") or {}).get("full_name") or "")
    if login not in (sc.get("app_logins") or []):
        return "human", []
    out: List[Finding] = []
    if head_repo != base_repo:
        out.append(c.finding("S1", "head.repo", "AI App PR은 같은 저장소 브랜치에서만 연다", base_repo))
    allowed = (sc.get("allowed") or {}).get(base)
    if allowed is None:
        out.append(c.finding("S2", "base", f"AI App이 PR을 낼 수 없는 base: {base}", sorted(sc["allowed"])))
        allowed = []
    if head.startswith("promote/"):
        out.append(c.finding("S6", "head", "운영 반영(dev→main) PR은 8단계 G2에서 연다", None))
    for f in files:
        name = f.get("filename", "")
        status = f.get("status", "")
        if c.any_match(name, sc.get("forbidden") or []):
            out.append(c.finding("S4", name, "AI App이 바꿀 수 없는 경로", None))
            continue
        if not c.any_match(name, allowed):
            out.append(c.finding("S3", name, f"base {base}에서 허용되지 않은 경로", allowed))
        if status in ("removed", "renamed"):
            out.append(c.finding("S5", name, f"값 파일 {('삭제' if status == 'removed' else '이름 변경')} 금지", None))
        prev = f.get("previous_filename")
        if prev and c.any_match(prev, sc.get("forbidden") or []):
            out.append(c.finding("S4", prev, "금지 경로에서 옮겨 온 파일", None))
    return "app", out


def summary(kind: str, out: List[Finding], pr: Dict[str, Any]) -> str:
    lines = ["## ops-scope", ""]
    who = (pr.get("user") or {}).get("login")
    if kind == "human":
        lines.append(f"사람이 연 PR(`{who}`): 범위 검사 대상 아님. 자동 병합 대상도 아니며 CODEOWNERS 승인이 필요하다.")
    elif not out:
        lines.append(f"AI App PR(`{who}`): base `{pr['base']['ref']}`의 허용 경로만 바꿈 → 통과")
    else:
        lines += [f"AI App PR(`{who}`): 거절 {len(out)}건", "", "| 규칙 | 대상 | 이유 |", "|---|---|---|"]
        lines += [f"| {f['rule']} | `{f['field']}` | {f['reason']} |" for f in out]
    return "\n".join(lines) + "\n"


def main() -> int:
    import gh
    repo = os.environ["GITHUB_REPOSITORY"]
    number = int(os.environ["PR_NUMBER"])
    cat = c.load()
    pr = gh.pr(repo, number)
    kind, out = judge(cat, pr, gh.pr_files(repo, number))
    text = summary(kind, out, pr)
    print(text)
    c.emit_findings("ops-scope", out)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
            fh.write(text)
    res = os.environ.get("OPS_RESULT_FILE")
    if res:
        Path(res).write_text(json.dumps({"check": "ops-scope", "kind": kind, "findings": out}, ensure_ascii=False), "utf-8")
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main())
