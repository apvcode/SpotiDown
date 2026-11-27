"""Batch input parsing and dry-run reporting for the download command."""

import os
from typing import Iterable, List, Optional


class BatchInputError(ValueError):
    """A --list file is missing or unreadable."""


def read_target_list(path: str) -> List[str]:
    """
    Read one target per line.

    Blank lines are ignored and ``#`` starts a comment, so a list file can be
    annotated and reused.
    """
    if not os.path.exists(path):
        raise BatchInputError(f"List file not found: {path}")
    try:
        with open(path, encoding="utf-8-sig") as handle:
            lines = handle.readlines()
    except OSError as exc:
        raise BatchInputError(f"Could not read {path}: {exc}") from exc

    targets: List[str] = []
    for line in lines:
        text = line.split("#", 1)[0].strip()
        if text:
            targets.append(text)
    return targets


def format_dry_run_line(index: int, target: str, action: str) -> str:
    """One row of the dry-run table."""
    return f"{index}. {target} -> {action}"


def describe_plan(
    target: str,
    is_youtube: bool,
    is_spotify: bool,
    output_dir: str,
    fmt: str,
    smart_folders: bool,
) -> str:
    """Plain-language summary of what a download would do."""
    if is_youtube:
        kind = "YouTube video"
    elif is_spotify:
        kind = "Spotify item"
    else:
        kind = "search query"
    folder = os.path.join(output_dir, "Artist/Album") if smart_folders else output_dir
    return f"{kind}: {target} | {fmt.upper()} | folder: {folder}"


def summarize_dry_run(targets: Iterable[str], lines: Optional[List[str]] = None) -> None:
    """Print the dry-run result with rich, keeping this module dependency-free."""
    from rich.console import Console
    from rich.panel import Panel

    console = Console()
    body = "\n".join(lines or [f"- {t}" for t in targets]) or "[dim]nothing to do[/dim]"
    console.print(Panel.fit(
        f"[bold cyan]Dry run — nothing was downloaded[/bold cyan]\n{body}",
        border_style="cyan",
    ))
