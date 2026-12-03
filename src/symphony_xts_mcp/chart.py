"""Loopback chart host sharing the read-only service with MCP."""

from pathlib import Path

from starlette.applications import Starlette
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from .models import SECONDS
from .service import Service

ASSETS = Path(__file__).with_name("web")


def create_app(service: Service):
    async def page(request):
        return FileResponse(ASSETS / "index.html")

    def history(request):
        try:
            p = request.query_params
            segment, instrument, start, end = int(p["segment"]), int(p["instrument"]), int(p["from"]), int(p["to"])
            interval = p.get("interval", "5m")
            if interval not in SECONDS:
                raise ValueError
            result = service.history(segment, instrument, start, end, interval)
            if result["ok"] and result["data"]["bars"]:
                analysis = service.analyze({"bars": result["data"]["bars"], "interval": interval})
                if not analysis["ok"]:
                    return JSONResponse(analysis, status_code=422)
                result["data"]["analysis"] = analysis["data"]
            return JSONResponse(result)
        except (ValueError, KeyError):
            return JSONResponse(
                {
                    "ok": False,
                    "error": "INVALID_REQUEST",
                    "message": "Use a valid segment, instrument ID, interval and UTC-second range.",
                },
                status_code=422,
            )

    def quote(request):
        try:
            p = request.query_params
            result = service.quotes(
                [dict(exchangeSegment=int(p["segment"]), exchangeInstrumentID=int(p["instrument"]))]
            )
            return JSONResponse(result)
        except (ValueError, KeyError):
            return JSONResponse(
                {"ok": False, "error": "INVALID_REQUEST", "message": "Invalid instrument identifiers."}, status_code=422
            )

    def status(request):
        return JSONResponse(service.status())

    return Starlette(
        routes=[
            Route("/", page),
            Route("/charts", page),
            Route("/api/history", history),
            Route("/api/quote", quote),
            Route("/api/status", status),
            Mount("/assets", app=StaticFiles(directory=ASSETS)),
        ]
    )
