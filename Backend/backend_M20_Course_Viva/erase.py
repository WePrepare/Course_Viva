"""Erase one student: M20's part of Settings' "Delete everything" (2026-12-10).

Settings promised "delete all of it" and called only M04, so every viva stayed here with each
answer the student gave, and so did the material they uploaded. This removes:

- their vivas and every turn of them;
- material only they could see (private) or still waiting for review (held): the row, its pages,
  its search entries, the questions drawn from it, and the stored file unless another row still
  uses the same file (files are stored once by content);
- nothing of material already shared with everyone: other students' vivas stand on it. It stays,
  and stops naming who added it.
"""

from __future__ import annotations

from sqlalchemy import text
from sqlmodel import Session, select

from . import storage
from .db import FTS_TABLE
from .models import BankPage, Material, MaterialPage, Question, Viva, VivaTurn

#: Material that is the uploader's alone until a reviewer shares it.
OWN = ("private", "held")


def erase(db: Session, student: str) -> dict[str, int]:
    """Delete everything M20 holds on `student`. Returns rows removed per kind."""
    removed: dict[str, int] = {}

    def gone(kind: str, rows: list) -> None:
        for row in rows:
            db.delete(row)
        if rows:
            removed[kind] = removed.get(kind, 0) + len(rows)
        # Now, not at commit: the rows below them hold foreign keys to these.
        db.flush()

    vivas = db.exec(select(Viva).where(Viva.student == student)).all()
    ids = [v.id for v in vivas]
    if ids:
        gone("vivaturn", db.exec(select(VivaTurn).where(VivaTurn.viva_id.in_(ids))).all())
    gone("viva", list(vivas))

    files = []
    mine = db.exec(select(Material).where(Material.added_by == student)).all()
    for material in mine:
        if material.visibility not in OWN:
            # Shared with everyone and in use; it stays, without its uploader's name.
            material.added_by = f"erased-{material.id}"
            db.add(material)
            removed["material_unnamed"] = removed.get("material_unnamed", 0) + 1
            continue
        db.exec(text(f"DELETE FROM {FTS_TABLE} WHERE material_id = :m").bindparams(m=material.id))
        gone(
            "materialpage",
            db.exec(select(MaterialPage).where(MaterialPage.material_id == material.id)).all(),
        )
        gone("bankpage", db.exec(select(BankPage).where(BankPage.material_id == material.id)).all())
        gone("question", db.exec(select(Question).where(Question.material_id == material.id)).all())
        if material.sha256:
            files.append((material.sha256, material.filename or ""))
        gone("material", [material])
    db.commit()

    for digest, filename in files:
        still = db.exec(select(Material).where(Material.sha256 == digest)).first()
        path = storage.path_for(digest, filename)
        if still is None and path.exists():
            path.unlink()
            removed["stored_files"] = removed.get("stored_files", 0) + 1
    return removed
