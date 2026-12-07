"""分词。"""

from __future__ import annotations

import re
import unicodedata

#: 分词规则变了，索引缓存必须失效。
TOKENIZER_VERSION = "tokenizer-3"

#: 英文/数字串整体保留；连续汉字按二元组切分，解决中文问句没有空格的问题。
_TOKEN = re.compile(r"[a-z0-9]+(?:[._\-/][a-z0-9]+)*|[\u4e00-\u9fff]+")

#: 中文里几乎不携带信息的字。只用在“查询覆盖率”上，索引照常保留全部词。
STOP_CHARS = frozenset("的了吗呢是在有和与及或就都也还把被给对从向于个些这那哪什么怎样如何多少几请帮我你他它可以能要想会一下少吧啊呀们么样过得着为所")
STOP_WORDS = frozenset("the a an of to in is are and or for on at it this that how what".split())


def normalise(text: str) -> str:
    """全角转半角、统一大小写，比较与分词都走这一层。"""
    return unicodedata.normalize("NFKC", text or "").lower()


def tokenize(text: str) -> list[str]:
    """英文按词、中文按二元组切词，直接喂给 BM25。

    中文问句通常没有空格，按空白切会整句变成一个 token，永远匹配不上文档。
    二元组不依赖第三方分词库，对“外卖订单”“提前闭店”这类短语够用。
    """
    tokens: list[str] = []
    for match in _TOKEN.finditer(normalise(text)):
        part = match.group()
        if part.isascii():
            tokens.append(part)
        elif len(part) == 1:
            tokens.append(part)
        else:
            tokens.extend(part[index : index + 2] for index in range(len(part) - 1))
    return tokens


def content_tokens(text: str) -> list[str]:
    """去掉虚词之后的查询词，用来算“这个问题被文档覆盖了多少”。"""
    kept = []
    for token in tokenize(text):
        if token in STOP_WORDS:
            continue
        if all(char in STOP_CHARS for char in token):
            continue
        kept.append(token)
    return kept
