"""Draws figures for the pages (backend/core/figures). A figure is stored and sent as data; a page asks for
it to be drawn with its own parameters (label size, room, weight, fonts, colours, mark conventions; see
figures.design.Params) and asks again when they change. The endpoint only passes them on."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.core import figures


class RenderRequest(BaseModel):
    figure: dict
    params: dict = Field(default_factory=dict, description='figures.design.Params as data: text, width, unit, '
                         'weight, font, name_font, palette {ink, …}, marks ("modern", "exam" or an object).')
    emphasis: list[str] = Field(default_factory=list, description="Parts to emphasise: 'AB', 'ABC', '∠B'.")


def create_router() -> APIRouter:
    router = APIRouter(prefix='/api/figures', tags=['figures'])

    @router.post('/render')
    def render(body: RenderRequest):
        if not figures.has_figure({'figure': body.figure}):
            raise HTTPException(400, 'Obrázek nemá žádný panel')
        try:
            params = figures.params_from(body.params)
        except (KeyError, TypeError, ValueError) as e:
            raise HTTPException(400, f'Neplatné parametry obrázku: {e}') from None
        if not 6 <= params.text <= 60 or not 100 <= params.width <= 3000:
            raise HTTPException(400, 'Velikost písma nebo šířka obrázku je mimo rozsah')
        figure = figures.emphasize(body.figure, body.emphasis) if body.emphasis else body.figure
        try:
            return {'svg': figures.render(figure, params)}
        except (KeyError, TypeError, ValueError, ZeroDivisionError) as e:
            raise HTTPException(422, f'Obrázek nejde nakreslit: {e}') from None

    return router
