"""FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from .data.loader import load_cra_data
from .api.routes import router, set_cra_data


@asynccontextmanager
async def lifespan(app: FastAPI):
    cra = load_cra_data()
    set_cra_data(cra)
    yield


app = FastAPI(
    title="Canadian Payroll Deductions Calculator",
    description="Employee deductions under CRA T4127 and Revenu Québec TP-1015.F-V (2026)",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(router)
