import json
import os

from fastapi import Header, HTTPException, Request

from app.config import APP_ENV, REGION, USER_POOL_ID, CLIENT_ID


def current_user(
    request: Request,
    authorization: str | None = Header(default=None),
):
    # Keep local synthetic-data demo authentication.
    if APP_ENV == "local" and os.getenv("ALLOW_DEV_AUTH") == "true":
        if authorization and authorization.startswith("Bearer dev-"):
            token = authorization.removeprefix("Bearer ")
            if token in ("dev-claimant", "dev-assessor"):
                role = token.removeprefix("dev-")
                return {"sub": role + "-demo", "role": role}

    # Only accept verified claims from our API Gateway integration.
    event = request.scope.get("aws.event") or {}
    context = event.get("requestContext") or {}
    authorizer = context.get("authorizer") or {}
    claims = (authorizer.get("jwt") or {}).get("claims") or {}

    issuer = (
        f"https://cognito-idp.{REGION}.amazonaws.com/{USER_POOL_ID}"
    )

    if (
        context.get("apiId") != "ja2kudsz8h"
        or claims.get("iss") != issuer
        or claims.get("token_use") != "access"
        or claims.get("client_id") != CLIENT_ID
        or not claims.get("sub")
    ):
        raise HTTPException(
            status_code=401,
            detail="Verified Cognito access token required",
        )

    groups = claims.get("cognito:groups", [])

    if isinstance(groups, str):
        try:
            groups = json.loads(groups)
        except json.JSONDecodeError:
            groups = groups.strip("[]").split(",")

    if not isinstance(groups, list):
        groups = []

    groups = [str(g).strip().strip("'\"") for g in groups]

    role = "assessor" if "assessor" in groups else "claimant"

    return {"sub": claims["sub"], "role": role}


def assessor(user):
    if user["role"] != "assessor":
        raise HTTPException(403, "Assessor role required")
