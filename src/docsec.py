"""문서를 절 단위로 자른다.

문서 전체에서 낱말을 찾는 검사는 **다른 절에 같은 말이 있으면 그냥 통과한다.** 지운
자리를 보려면 그 자리만 봐야 한다. 이 저장소에서 같은 함정에 다섯 번 걸렸고, 다섯 번째는
7단계에서 5절을 새로 쓰자 1.2절의 검사가 저절로 느슨해진 것이었다 — 5절에 "단정하지
않는다" 가 들어가면서 1.2절의 같은 문장을 지워도 통과했다.

그래서 검사를 **문서 전체가 아니라 절에** 걸 수 있게 따로 뺀다.
"""
from __future__ import annotations

import re

_HEAD = re.compile(r"^#{2,6} ", re.M)


def sec(doc: str, head: str) -> str:
    """`head` 로 시작하는 절의 본문만 돌려준다. 그 절이 없으면 빈 문자열이다.

    빈 문자열을 돌려주는 것이 중요하다. 절 제목이 바뀌면 그 절을 겨냥한 검사가
    **통과하지 않고 걸린다.**
    """
    i = doc.find(head)
    if i < 0:
        return ""
    m = _HEAD.search(doc, i + len(head))
    return doc[i:m.start()] if m else doc[i:]
