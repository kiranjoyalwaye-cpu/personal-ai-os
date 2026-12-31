# SPDX-FileCopyrightText: 2026 Kiran Joy Pynadath and contributors
# SPDX-License-Identifier: MIT
"""Single-origin, loopback-first dashboard server."""
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from gui.backend.agents_api import router as agents_router
from gui.backend.api import router
from gui.backend.conversation import router as conversation_router
from gui.backend.workspace import router as workspace_router

def create_app():
    app=FastAPI(title="Personal AI OS",version="1.0.0")
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=["localhost","127.0.0.1","[::1]","testserver"])
    @app.middleware("http")
    async def local_origin(request:Request,call_next):
        # No cross-origin writes; block browser DNS rebinding and CSRF.
        origin=request.headers.get("origin")
        if origin and origin != str(request.base_url).rstrip("/"):
            return JSONResponse({"detail":"Cross-origin requests are not allowed"},status_code=403)
        if request.headers.get("sec-fetch-site")=="cross-site":
            return JSONResponse({"detail":"Cross-site requests are not allowed"},status_code=403)
        response=await call_next(request)
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["Content-Security-Policy"]="default-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; object-src 'none'; frame-ancestors 'none'"
        response.headers["Cache-Control"]="no-store"
        response.headers["Permissions-Policy"]="camera=(), microphone=(self)"
        return response
    app.include_router(router)
    app.include_router(agents_router)
    app.include_router(conversation_router)
    app.include_router(workspace_router)
    app.mount("/",StaticFiles(directory=Path(__file__).resolve().parents[1]/"frontend",html=True),name="frontend")
    return app

app=create_app()
