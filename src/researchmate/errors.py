import logging
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from langgraph.errors import GraphRecursionError

class NoPendingApprovalError(Exception):
    pass

class InterruptIdMismatchError(Exception):
    pass

def no_pending_handler(request: Request, exc: NoPendingApprovalError):
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"status": "error", "message": "No pending approval for this thread"},
    )

def interrupt_id_mismatch_handler(request: Request, exc: InterruptIdMismatchError):
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"status": "error", "message": "Interrupt id's doesn't match"}
    )

def recursion_error_handler(request: Request, exc: GraphRecursionError):
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"status": "error", "message": "Stopped. Step limit reached!"}
    )

def unhandled_handler(request: Request, exc: Exception):
    logging.error("Unhandled error", exc_info=exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"status": "error", "message": "Something went wrong"},
    )

def register_exception_handlers(app: FastAPI):
    app.add_exception_handler(NoPendingApprovalError, no_pending_handler)
    app.add_exception_handler(InterruptIdMismatchError, interrupt_id_mismatch_handler)
    app.add_exception_handler(GraphRecursionError, recursion_error_handler)
    app.add_exception_handler(Exception, unhandled_handler)