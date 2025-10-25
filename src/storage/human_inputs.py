from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

from playwright.sync_api import Locator

ATTR_PRIORITY = [
    "name",
    "id",
    "aria-label",
    "aria-labelledby",
    "data-test-form-field",
    "placeholder",
]


@dataclass(frozen=True)
class FieldDescriptor:
    attr: str
    attr_value: str
    tag: str
    label: Optional[str] = None

    @property
    def key(self) -> str:
        return f"{self.tag}:{self.attr}:{self.attr_value}"


class HumanInputStore:
    def __init__(self, path: Path | str = Path("state/human_inputs.json")) -> None:
        self.path = Path(path)
        self.data: Dict[str, Dict[str, str]] = {}
        self._dirty = False
        self._load()

    def _load(self) -> None:
        if self.path.exists():
            try:
                self.data = json.loads(self.path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                self.data = {}
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.data = {}

    def get(self, descriptor: FieldDescriptor) -> Optional[str]:
        entry = self.data.get(descriptor.key)
        if entry:
            return entry.get("value")
        return None

    def remember(self, descriptor: FieldDescriptor, value: str) -> None:
        existing = self.data.get(descriptor.key)
        if existing and existing.get("value") == value:
            return
        self.data[descriptor.key] = {
            "value": value,
            "attr": descriptor.attr,
            "attr_value": descriptor.attr_value,
            "tag": descriptor.tag,
            "label": descriptor.label or "",
            "updated_at": datetime.utcnow().isoformat() + "Z",
        }
        self._dirty = True

    def save_if_dirty(self) -> None:
        if not self._dirty:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
        self._dirty = False


def describe_field(field: Locator) -> Optional[FieldDescriptor]:
    attr_name = None
    attr_value = None
    for attr in ATTR_PRIORITY:
        try:
            raw = field.get_attribute(attr)
        except Exception:
            raw = None
        if raw:
            value = raw.strip()
            if value:
                attr_name = attr
                attr_value = value
                break
    label_text = None
    if not attr_value:
        try:
            label_text = field.evaluate(
                """(el) => {
                    if (el.id) {
                        const byFor = document.querySelector(`label[for='${el.id}']`);
                        if (byFor && byFor.innerText) return byFor.innerText.trim();
                    }
                    const closest = el.closest('label');
                    if (closest && closest.innerText) return closest.innerText.trim();
                    if (el.getAttribute('placeholder')) return el.getAttribute('placeholder').trim();
                    return '';
                }"""
            )
        except Exception:
            label_text = None
        if label_text:
            attr_name = "label"
            attr_value = label_text

    if not attr_value or not attr_name:
        return None

    try:
        tag = field.evaluate("(el) => el.tagName.toLowerCase()")
    except Exception:
        tag = "input"

    return FieldDescriptor(attr=attr_name, attr_value=attr_value, tag=tag, label=label_text)
