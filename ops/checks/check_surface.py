#!/usr/bin/env python3
"""ops-check 값 검사: PR이 바꾼 값 파일을 카탈로그의 엄격 스키마·늘리기만 규칙으로 검사하고, base 작업 폴더에 얹는다.

pull_request에서 base.sha 쪽 코드로 돌고, PR에서는 카탈로그에 있는 값 파일의 내용만 API로 받는다(코드 실행 없음).
얹은 뒤 워크플로가 같은 폴더에서 terraform plan(값 검증 모듈)과 비용 검사를 돌린다.
규칙 V1 카탈로그 밖 값 파일, V2 형식, V3 스키마, V4 늘리기만, V6 요청서(5단계 전 미수신).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog as c  # noqa: E402

DATA_PATTERNS = ["ops/surface/**", "ops/requests/**", "terraform/surface.auto.tfvars.json", "terraform/*/surface.auto.tfvars.json"]


def evaluate(cat: Dict[str, Any], files: List[Dict[str, Any]], read_head: Callable[[str], Optional[str]],
             read_base: Callable[[str], Optional[str]]) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    overlay: Dict[str, str] = {}
    skipped: List[str] = []
    roots = set()
    for f in files:
        name, status = f.get("filename", ""), f.get("status", "")
        if name in cat["surfaces"]:
            if status in ("removed", "renamed"):
                findings.append(c.finding("V1", name, "값 파일 삭제·이름 변경 금지", None))
                continue
            text = read_head(name)
            if text is None:
                findings.append(c.finding("V1", name, "PR에서 값 파일을 읽지 못함", None))
                continue
            data, errs = c.parse_surface(cat, name, text)
            if errs:
                findings += [dict(e, field=f"{name}:{e['field']}") for e in errs]
                continue
            errs = c.validate(c.schema_for(cat, name), data)
            base_text = read_base(name)
            base_data = c.parse_surface(cat, name, base_text)[0] if base_text is not None else None
            errs += c.grow_only(cat, name, base_data, data)
            findings += [dict(e, field=f"{name}:{e['field']}") for e in errs]
            overlay[name] = text
            if cat["surfaces"][name].get("root"):
                roots.add(cat["surfaces"][name]["root"])
        elif c.any_match(name, ["ops/requests/**"]):
            findings.append(c.finding("V6", name, "후속 실행 요청서는 5단계(요청 상태 Issue) 전에는 받지 않음", None))
        elif c.any_match(name, DATA_PATTERNS):
            findings.append(c.finding("V1", name, "카탈로그에 없는 값 파일", sorted(cat["surfaces"])))
        else:
            skipped.append(name)
    return {"findings": findings, "overlay": overlay, "roots": sorted(roots), "skipped": skipped}


def summary(res: Dict[str, Any]) -> str:
    lines = ["## ops-check · 값 검사", ""]
    if res["overlay"]:
        lines.append("검사한 값 파일: " + ", ".join(f"`{p}`" for p in res["overlay"]))
    if res["skipped"]:
        lines.append(f"값 파일이 아닌 변경 {len(res['skipped'])}개: 값 검사 대상 아님(코드는 CODEOWNERS 승인·C03이 다룸)")
    if not res["findings"]:
        lines.append("거절 0건")
    else:
        lines += ["", f"거절 {len(res['findings'])}건", "", "| 규칙 | 대상 | 이유 | 허용 |", "|---|---|---|---|"]
        lines += [f"| {f['rule']} | `{f['field']}` | {f['reason']} | {json.dumps(f['allowed'], ensure_ascii=False) if f['allowed'] is not None else ''} |"
                  for f in res["findings"]]
    return "\n".join(lines) + "\n"


def main() -> int:
    import gh
    repo = os.environ["GITHUB_REPOSITORY"]
    number = int(os.environ["PR_NUMBER"])
    head_sha = os.environ["HEAD_SHA"]
    work = Path(os.environ.get("BASE_TREE", c.ROOT))
    cat = c.load()

    def read_base(p: str) -> Optional[str]:
        fp = work / p
        return fp.read_text(encoding="utf-8") if fp.is_file() else None

    res = evaluate(cat, gh.pr_files(repo, number), lambda p: gh.file_at(repo, p, head_sha), read_base)
    for p, text in res["overlay"].items():  # base 코드 위에 PR의 값 파일만 얹는다
        (work / p).parent.mkdir(parents=True, exist_ok=True)
        (work / p).write_text(text, encoding="utf-8")
    text = summary(res)
    print(text)
    c.emit_findings("ops-check/values", res["findings"])
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
            fh.write(text)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
            fh.write(f"roots={json.dumps(res['roots'])}\nchanged={'true' if res['overlay'] else 'false'}\n")
    if os.environ.get("OPS_RESULT_FILE"):
        Path(os.environ["OPS_RESULT_FILE"]).write_text(
            json.dumps({"check": "ops-check/values", "findings": res["findings"], "files": sorted(res["overlay"])},
                       ensure_ascii=False), "utf-8")
    return 1 if res["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
