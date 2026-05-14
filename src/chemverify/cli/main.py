"""CLI entry point for chemverify."""

from __future__ import annotations

import json
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from chemverify.notebook.parser import parse_notebook
from chemverify.notebook.staleness import detect_hidden_state, detect_staleness
from chemverify.scoring.reproducibility import compute_reproducibility_score

console = Console()


@click.group()
@click.version_option()
def cli() -> None:
    """chemverify — Deterministic verification for chemistry notebook workflows."""


@cli.command()
@click.argument("notebook", type=click.Path(exists=True, path_type=Path))
def check(notebook: Path) -> None:
    """Run all verification checks on a notebook."""
    structure = parse_notebook(notebook)
    staleness = detect_staleness(structure.cells)
    hidden_state = detect_hidden_state(structure.cells)
    score = compute_reproducibility_score(structure.cells)

    console.print(Panel(f"[bold]{notebook.name}[/bold]", title="chemverify"))
    console.print(f"  Cells: {structure.cell_count} ({structure.language})")
    console.print(f"  Kernel: {structure.kernel_spec}")
    console.print()

    if staleness.warnings:
        table = Table(title="Staleness Warnings")
        table.add_column("Cell", style="cyan")
        table.add_column("Severity", style="red")
        table.add_column("Issue")
        for w in staleness.warnings:
            table.add_row(str(w.cell_index), w.severity, w.message)
        console.print(table)
        console.print()

    if hidden_state:
        table = Table(title="Hidden State")
        table.add_column("Cell", style="cyan")
        table.add_column("Variable", style="yellow")
        table.add_column("Issue")
        for w in hidden_state:
            table.add_row(str(w.cell_index), w.variable, w.message)
        console.print(table)
        console.print()

    table = Table(title="Reproducibility Score")
    table.add_column("Component")
    table.add_column("Score", justify="right")
    table.add_column("Details")
    for c in score.components:
        color = "green" if c.score >= 0.8 else "yellow" if c.score >= 0.5 else "red"
        table.add_row(c.name, f"[{color}]{c.score:.2f}[/{color}]", c.details)
    console.print(table)
    console.print()
    console.print(
        f"  Overall: [bold]{score.overall_score:.2f}[/bold] "
        f"(Grade: {score.grade}, Risk: {score.risk_level})"
    )


@cli.command()
@click.argument("notebook", type=click.Path(exists=True, path_type=Path))
def staleness(notebook: Path) -> None:
    """Detect stale outputs and execution anomalies."""
    structure = parse_notebook(notebook)
    report = detect_staleness(structure.cells)

    if not report.warnings:
        console.print("[green]No staleness issues detected.[/green]")
        return

    for w in report.warnings:
        severity_color = "red" if w.severity == "error" else "yellow"
        console.print(f"  [{severity_color}]{w.severity.upper()}[/{severity_color}] {w.message}")

    console.print(f"\n  Linear execution: {'Yes' if report.is_linear else '[red]No[/red]'}")


@cli.command()
@click.argument("notebook", type=click.Path(exists=True, path_type=Path))
def lineage(notebook: Path) -> None:
    """Extract variable dependency lineage from a notebook."""
    from chemverify.notebook.parser import build_dependency_graph

    structure = parse_notebook(notebook)
    deps = build_dependency_graph(structure.cells)

    table = Table(title="Variable Lineage")
    table.add_column("Cell", style="cyan")
    table.add_column("Defines", style="green")
    table.add_column("Uses", style="yellow")

    for dep in deps:
        table.add_row(
            str(dep.cell_index),
            ", ".join(dep.defines) or "-",
            ", ".join(dep.uses[:10]) or "-",
        )

    console.print(table)


@cli.command()
@click.argument("notebook", type=click.Path(exists=True, path_type=Path))
@click.option("--format", "fmt", type=click.Choice(["json", "text"]), default="text")
def report(notebook: Path, fmt: str) -> None:
    """Generate a full verification report."""
    structure = parse_notebook(notebook)
    staleness_report = detect_staleness(structure.cells)
    hidden_state = detect_hidden_state(structure.cells)
    score = compute_reproducibility_score(structure.cells)

    if fmt == "json":
        output = {
            "notebook": str(notebook),
            "cell_count": structure.cell_count,
            "kernel": structure.kernel_spec,
            "language": structure.language,
            "staleness": {
                "linear_execution": staleness_report.is_linear,
                "warning_count": len(staleness_report.warnings),
                "warnings": [
                    {"cell": w.cell_index, "severity": w.severity, "message": w.message}
                    for w in staleness_report.warnings
                ],
            },
            "hidden_state": [{"cell": w.cell_index, "variable": w.variable} for w in hidden_state],
            "score": {
                "overall": round(score.overall_score, 3),
                "grade": score.grade,
                "risk_level": score.risk_level,
                "components": [
                    {"name": c.name, "score": round(c.score, 3), "details": c.details}
                    for c in score.components
                ],
            },
        }
        console.print_json(json.dumps(output))
    else:
        console.print(Panel(f"[bold]Verification Report: {notebook.name}[/bold]"))
        console.print(f"  Score: {score.overall_score:.2f} ({score.grade})")
        console.print(f"  Risk: {score.risk_level}")
        console.print(f"  Staleness warnings: {len(staleness_report.warnings)}")
        console.print(f"  Hidden state issues: {len(hidden_state)}")
        console.print(f"  Linear execution: {staleness_report.is_linear}")


if __name__ == "__main__":
    cli()
