"""Controller: list, fetch, create, edit, and delete skills (stored on disk)."""
from typing import Any

from fastapi import APIRouter, HTTPException

from ..models import skills
from ..schemas import SkillIn

router = APIRouter()


@router.get("/api/skills")
def list_skills() -> Any:
    return skills.list_skills()


@router.get("/api/skills/{name}")
def get_skill(name: str) -> Any:
    s = skills.get_skill(name)
    if not s:
        raise HTTPException(404, f"Unknown skill: {name}")
    return s


@router.post("/api/skills")
def create_skill(body: SkillIn) -> Any:
    try:
        return skills.save_skill(
            name=body.name,
            description=body.description,
            content=body.content,
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.put("/api/skills/{name}")
def update_skill(name: str, body: SkillIn) -> Any:
    try:
        return skills.save_skill(
            name=name,
            description=body.description,
            content=body.content,
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.delete("/api/skills/{name}")
def delete_skill(name: str) -> Any:
    try:
        skills.delete_skill(name)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {"deleted": name}
