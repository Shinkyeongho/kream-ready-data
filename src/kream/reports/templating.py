"""templates/ 폴더의 글에 값을 채운다. 빠진 값이 있으면 KeyError로 멈춘다."""
from pathlib import Path
from string import Template

TEMPLATES = Path(__file__).with_name("templates")


def read_template(name: str) -> str:
    return (TEMPLATES / name).read_text(encoding="utf-8")


def fill(text: str, values: dict[str, object]) -> str:
    return Template(text).substitute(values)
