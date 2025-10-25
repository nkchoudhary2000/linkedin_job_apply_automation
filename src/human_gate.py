from __future__ import annotations


def _banner(text: str) -> None:
    border = "=" * 80
    print(f"\n{border}\n{text}\n{border}\n")


def pause_for_human(message: str = "Complete the step in the browser, then press ENTER here.") -> None:
    _banner(message)
    input("Press ENTER when ready...")


def confirm_yes_no(prompt: str) -> bool:
    answer = input(f"{prompt} [y/N]: ").strip().lower()
    return answer in {"y", "yes"}

