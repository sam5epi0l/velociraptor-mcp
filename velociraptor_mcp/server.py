from __future__ import annotations

import asyncio
import json
import os
import shutil
from enum import Enum
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, ConfigDict, Field, field_validator


CHARACTER_LIMIT = 25_000
DEFAULT_TIMEOUT_SECONDS = 60
DEFAULT_LIMIT = 50
MAX_LIMIT = 500

mcp = FastMCP("velociraptor_mcp")


class ResponseFormat(str, Enum):
    MARKDOWN = "markdown"
    JSON = "json"


class StrictModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )


class QueryInput(StrictModel):
    query: str = Field(
        ...,
        description="Server-side VQL to execute, for example 'SELECT * FROM info()'.",
        min_length=1,
    )
    env: dict[str, str] = Field(
        default_factory=dict,
        description="VQL environment variables passed as --env key=value. Use this instead of string interpolation.",
    )
    timeout_seconds: int = Field(
        default=DEFAULT_TIMEOUT_SECONDS,
        ge=1,
        le=3600,
        description="Maximum time to allow the CLI/API query to run.",
    )
    max_rows: int = Field(
        default=DEFAULT_LIMIT,
        ge=1,
        le=MAX_LIMIT,
        description="Maximum result rows to return after parsing JSONL output.",
    )
    response_format: ResponseFormat = Field(
        default=ResponseFormat.MARKDOWN,
        description="Return 'markdown' for concise display or 'json' for structured rows.",
    )

    @field_validator("env")
    @classmethod
    def validate_env(cls, value: dict[str, str]) -> dict[str, str]:
        for key, item in value.items():
            if not key or not key.replace("_", "").isalnum():
                raise ValueError(f"Invalid env key {key!r}; use letters, digits, and underscores.")
            if not isinstance(item, str):
                raise ValueError(f"Env value for {key!r} must be a string.")
        return value


class LimitInput(StrictModel):
    limit: int = Field(default=DEFAULT_LIMIT, ge=1, le=MAX_LIMIT, description="Maximum rows to return.")
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class ClientSearchInput(LimitInput):
    search: str = Field(
        default="",
        description="Velociraptor client search expression, for example 'host:workstation' or 'label:prod'.",
        max_length=500,
    )


class ClientInput(StrictModel):
    client_id: str = Field(..., description="Velociraptor client id, for example 'C.1234abcd'.", min_length=1)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class ArtifactListInput(LimitInput):
    name_filter: str = Field(
        default="",
        description="Regex filter applied to artifact names.",
        max_length=200,
    )


class ArtifactInput(StrictModel):
    artifact: str = Field(..., description="Artifact name, for example 'Generic.Client.Info'.", min_length=1)
    include_dependencies: bool = Field(default=False, description="Include dependent artifact definitions.")
    sanitize: bool = Field(default=True, description="Remove extra metadata from the artifact definition.")
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class CollectClientInput(StrictModel):
    client_id: str = Field(..., description="Client id to collect from, or 'server' for a server collection.", min_length=1)
    artifacts: list[str] = Field(..., description="Artifact names to collect.", min_length=1, max_length=50)
    env: dict[str, Any] = Field(
        default_factory=dict,
        description="Simple artifact parameters applied to all artifacts.",
    )
    spec: dict[str, Any] | None = Field(
        default=None,
        description="Per-artifact spec. Prefer this when artifacts need different parameters.",
    )
    urgent: bool = Field(default=False, description="Ask Velociraptor to prioritize this collection.")
    timeout: int | None = Field(default=None, ge=1, le=86400, description="Velociraptor collection timeout in seconds.")
    max_rows: int | None = Field(default=None, ge=1, description="Maximum rows fetched by the client collection.")
    max_bytes: int | None = Field(default=None, ge=1, description="Maximum bytes uploaded by the client collection.")
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class FlowInput(StrictModel):
    client_id: str = Field(..., description="Client id that owns the flow.", min_length=1)
    flow_id: str | None = Field(default=None, description="Optional flow id. Omit when listing flows.")
    limit: int = Field(default=DEFAULT_LIMIT, ge=1, le=MAX_LIMIT)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class FlowResultsInput(StrictModel):
    client_id: str = Field(..., description="Client id that owns the flow.", min_length=1)
    flow_id: str = Field(..., description="Flow id to read.", min_length=1)
    artifact: str = Field(..., description="Artifact name to retrieve from the flow.", min_length=1)
    source: str | None = Field(default=None, description="Optional artifact source name.")
    limit: int = Field(default=DEFAULT_LIMIT, ge=1, le=MAX_LIMIT)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class CancelFlowInput(StrictModel):
    client_id: str = Field(..., min_length=1)
    flow_id: str = Field(..., min_length=1)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class HuntListInput(LimitInput):
    hunt_id: str | None = Field(default=None, description="Optional hunt id to filter to one hunt.")


class CreateHuntInput(StrictModel):
    description: str = Field(..., description="Human-readable hunt description.", min_length=1, max_length=500)
    artifacts: list[str] = Field(..., description="Artifact names to collect.", min_length=1, max_length=50)
    spec: dict[str, Any] = Field(default_factory=dict, description="Per-artifact collection spec.")
    include_labels: list[str] = Field(default_factory=list, description="Only target clients with these labels.", max_length=50)
    exclude_labels: list[str] = Field(default_factory=list, description="Exclude clients with these labels.", max_length=50)
    os: Literal["", "windows", "linux", "darwin"] = Field(default="", description="Optional target OS filter.")
    expires_seconds: int = Field(default=18_000, ge=60, le=31_536_000, description="Hunt expiry from now in seconds.")
    pause: bool = Field(default=True, description="Create paused so a human can review before launch.")
    timeout: int | None = Field(default=None, ge=1, le=86400)
    max_rows: int | None = Field(default=None, ge=1)
    max_bytes: int | None = Field(default=None, ge=1)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class HuntInput(StrictModel):
    hunt_id: str = Field(..., min_length=1)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class HuntFlowsInput(StrictModel):
    hunt_id: str = Field(..., min_length=1)
    start_row: int = Field(default=0, ge=0)
    limit: int = Field(default=DEFAULT_LIMIT, ge=1, le=MAX_LIMIT)
    basic_info: bool = Field(default=True)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class HuntResultsInput(StrictModel):
    hunt_id: str = Field(..., min_length=1)
    artifact: str = Field(..., min_length=1)
    source: str | None = Field(default=None)
    limit: int = Field(default=DEFAULT_LIMIT, ge=1, le=MAX_LIMIT)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class VelociraptorError(RuntimeError):
    pass


def _binary() -> str:
    configured = os.environ.get("VELOCIRAPTOR_BIN", "velociraptor")
    found = shutil.which(configured) if os.path.sep not in configured else configured
    if not found:
        raise VelociraptorError(
            "Could not find the Velociraptor binary. Set VELOCIRAPTOR_BIN or add 'velociraptor' to PATH."
        )
    return found


def _api_config() -> str:
    api_config = os.environ.get("VELOCIRAPTOR_API_CONFIG")
    if not api_config:
        raise VelociraptorError(
            "VELOCIRAPTOR_API_CONFIG is not set. Generate one with "
            "'velociraptor --config server.config.yaml config api_client --name mcp > api_client.yaml'."
        )
    return api_config


async def _run_cli_query(query: str, env: dict[str, str] | None = None, timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS) -> tuple[list[dict[str, Any]], str]:
    cmd = [
        _binary(),
        "--api_config",
        _api_config(),
        "query",
        query,
        "--format",
        "jsonl",
        "--timeout",
        str(timeout_seconds),
    ]
    for key, value in (env or {}).items():
        cmd.extend(["--env", f"{key}={value}"])

    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout_seconds + 5)
    except asyncio.TimeoutError as exc:
        process.kill()
        await process.communicate()
        raise VelociraptorError(f"Velociraptor query timed out after {timeout_seconds} seconds.") from exc

    stderr_text = stderr.decode("utf-8", errors="replace").strip()
    stdout_text = stdout.decode("utf-8", errors="replace")
    if process.returncode != 0:
        hint = stderr_text or stdout_text.strip() or "no output"
        raise VelociraptorError(f"Velociraptor CLI exited with code {process.returncode}: {hint}")

    rows: list[dict[str, Any]] = []
    for line in stdout_text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            rows.append({"_raw": line})
            continue
        if isinstance(item, dict):
            rows.append(item)
        else:
            rows.append({"value": item})
    return rows, stderr_text


async def _query_rows(query: str, env: dict[str, str] | None = None, timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS, limit: int = DEFAULT_LIMIT) -> list[dict[str, Any]]:
    rows, _ = await _run_cli_query(query=query, env=env, timeout_seconds=timeout_seconds)
    return rows[:limit]


def _json_env(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _bool(value: bool) -> str:
    return "TRUE" if value else "FALSE"


def _optional_arg(name: str, value: Any) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, bool):
        return f", {name}={_bool(value)}"
    if isinstance(value, (int, float)):
        return f", {name}={value}"
    return f", {name}={name}"


def _limit_query(query: str, limit: int) -> str:
    return f"{query}\nLIMIT {limit}"


def _truncate(text: str) -> str:
    if len(text) <= CHARACTER_LIMIT:
        return text
    return (
        text[:CHARACTER_LIMIT]
        + "\n\n[truncated: response exceeded 25,000 characters. Use a smaller limit or a narrower filter.]"
    )


def _format_json(data: Any) -> str:
    return _truncate(json.dumps(data, ensure_ascii=False, indent=2, default=str))


def _format_markdown(title: str, rows: list[dict[str, Any]], empty: str = "No rows returned.") -> str:
    if not rows:
        return f"## {title}\n\n{empty}"
    lines = [f"## {title}", ""]
    for idx, row in enumerate(rows, 1):
        lines.append(f"### {idx}.")
        for key, value in row.items():
            if isinstance(value, (dict, list)):
                rendered = json.dumps(value, ensure_ascii=False, default=str)
            else:
                rendered = str(value)
            lines.append(f"- **{key}**: {rendered}")
        lines.append("")
    return _truncate("\n".join(lines).rstrip())


def _format_response(title: str, rows: list[dict[str, Any]], response_format: ResponseFormat) -> str:
    if response_format == ResponseFormat.JSON:
        return _format_json({"count": len(rows), "rows": rows})
    return _format_markdown(title, rows)


def _format_error(exc: Exception) -> str:
    return (
        "Velociraptor operation failed.\n\n"
        f"Reason: {exc}\n\n"
        "Check that VELOCIRAPTOR_API_CONFIG points to a valid API client config, "
        "the Velociraptor API server is reachable, and the API identity has the required permissions."
    )


@mcp.tool(
    name="velociraptor_run_vql",
    annotations={"title": "Run Velociraptor VQL", "readOnlyHint": False, "destructiveHint": True, "idempotentHint": False, "openWorldHint": True},
)
async def velociraptor_run_vql(params: QueryInput) -> str:
    """Run arbitrary server-side Velociraptor VQL through the API-backed CLI.

    Use this for advanced server automation, investigation queries, or operations not covered by a focused tool.
    Prefer env variables over string interpolation to avoid VQL injection.
    """
    try:
        rows = await _query_rows(params.query, params.env, params.timeout_seconds, params.max_rows)
        return _format_response("VQL Results", rows, params.response_format)
    except Exception as exc:
        return _format_error(exc)


@mcp.tool(
    name="velociraptor_server_info",
    annotations={"title": "Get Velociraptor Server Info", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
)
async def velociraptor_server_info(params: LimitInput) -> str:
    """Check Velociraptor API connectivity and return basic server-side info."""
    try:
        rows = await _query_rows("SELECT * FROM info()", limit=params.limit)
        return _format_response("Server Info", rows, params.response_format)
    except Exception as exc:
        return _format_error(exc)


@mcp.tool(
    name="velociraptor_search_clients",
    annotations={"title": "Search Velociraptor Clients", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
)
async def velociraptor_search_clients(params: ClientSearchInput) -> str:
    """Search clients using Velociraptor's GUI-style search syntax and return matching client records."""
    query = _limit_query(
        "SELECT client_id, os_info.hostname AS hostname, os_info.system AS os, "
        "os_info.release AS os_release, last_seen_at, last_ip, labels "
        "FROM clients(search=Search)",
        params.limit,
    )
    try:
        rows = await _query_rows(query, {"Search": params.search}, limit=params.limit)
        return _format_response("Clients", rows, params.response_format)
    except Exception as exc:
        return _format_error(exc)


@mcp.tool(
    name="velociraptor_get_client",
    annotations={"title": "Get Velociraptor Client", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
)
async def velociraptor_get_client(params: ClientInput) -> str:
    """Return detailed datastore information for one Velociraptor client."""
    query = "SELECT client_info(client_id=ClientId) AS client FROM scope()"
    try:
        rows = await _query_rows(query, {"ClientId": params.client_id}, limit=1)
        return _format_response("Client", rows, params.response_format)
    except Exception as exc:
        return _format_error(exc)


@mcp.tool(
    name="velociraptor_list_artifacts",
    annotations={"title": "List Velociraptor Artifacts", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
)
async def velociraptor_list_artifacts(params: ArtifactListInput) -> str:
    """List artifact definitions available in the Velociraptor repository."""
    where = "WHERE name =~ NameFilter" if params.name_filter else ""
    query = _limit_query(
        f"SELECT name, description, type, parameters FROM artifact_definitions() {where}",
        params.limit,
    )
    try:
        rows = await _query_rows(query, {"NameFilter": params.name_filter}, limit=params.limit)
        return _format_response("Artifacts", rows, params.response_format)
    except Exception as exc:
        return _format_error(exc)


@mcp.tool(
    name="velociraptor_describe_artifact",
    annotations={"title": "Describe Velociraptor Artifact", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
)
async def velociraptor_describe_artifact(params: ArtifactInput) -> str:
    """Return a full artifact definition, optionally with dependencies."""
    query = (
        "SELECT * FROM artifact_definitions("
        "names=parse_json_array(data=ArtifactNames), "
        f"deps={_bool(params.include_dependencies)}, sanitize={_bool(params.sanitize)})"
    )
    try:
        rows = await _query_rows(query, {"ArtifactNames": _json_env([params.artifact])}, limit=25)
        return _format_response("Artifact Definition", rows, params.response_format)
    except Exception as exc:
        return _format_error(exc)


@mcp.tool(
    name="velociraptor_collect_client",
    annotations={"title": "Collect Velociraptor Client Artifact", "readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
)
async def velociraptor_collect_client(params: CollectClientInput) -> str:
    """Schedule an artifact collection on a client and return the created flow request."""
    spec_or_env = "spec=parse_json(data=SpecJson)" if params.spec is not None else "env=parse_json(data=EnvJson)"
    query = (
        "SELECT collect_client("
        "client_id=ClientId, artifacts=parse_json_array(data=ArtifactsJson), "
        f"{spec_or_env}, urgent={_bool(params.urgent)}"
        f"{_optional_arg('timeout', params.timeout)}"
        f"{_optional_arg('max_rows', params.max_rows)}"
        f"{_optional_arg('max_bytes', params.max_bytes)}"
        ").request AS flow FROM scope()"
    )
    env = {
        "ClientId": params.client_id,
        "ArtifactsJson": _json_env(params.artifacts),
        "EnvJson": _json_env(params.env),
        "SpecJson": _json_env(params.spec or {}),
    }
    try:
        rows = await _query_rows(query, env, limit=10)
        return _format_response("Collection Scheduled", rows, params.response_format)
    except Exception as exc:
        return _format_error(exc)


@mcp.tool(
    name="velociraptor_list_flows",
    annotations={"title": "List Velociraptor Flows", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
)
async def velociraptor_list_flows(params: FlowInput) -> str:
    """List flows for a client, or return one flow when flow_id is supplied."""
    flow_filter = ", flow_id=FlowId" if params.flow_id else ""
    query = _limit_query(f"SELECT * FROM flows(client_id=ClientId{flow_filter})", params.limit)
    env = {"ClientId": params.client_id}
    if params.flow_id:
        env["FlowId"] = params.flow_id
    try:
        rows = await _query_rows(query, env, limit=params.limit)
        return _format_response("Flows", rows, params.response_format)
    except Exception as exc:
        return _format_error(exc)


@mcp.tool(
    name="velociraptor_get_flow",
    annotations={"title": "Get Velociraptor Flow", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
)
async def velociraptor_get_flow(params: FlowInput) -> str:
    """Return flow details from get_flow() for a client flow."""
    if not params.flow_id:
        return "flow_id is required for velociraptor_get_flow. Use velociraptor_list_flows to browse flows."
    query = "SELECT get_flow(client_id=ClientId, flow_id=FlowId) AS flow FROM scope()"
    try:
        rows = await _query_rows(query, {"ClientId": params.client_id, "FlowId": params.flow_id}, limit=1)
        return _format_response("Flow", rows, params.response_format)
    except Exception as exc:
        return _format_error(exc)


@mcp.tool(
    name="velociraptor_get_flow_results",
    annotations={"title": "Get Velociraptor Flow Results", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
)
async def velociraptor_get_flow_results(params: FlowResultsInput) -> str:
    """Read rows collected by an artifact in a client flow."""
    source_arg = ", source=SourceName" if params.source else ""
    query = _limit_query(
        "SELECT * FROM flow_results(client_id=ClientId, flow_id=FlowId, artifact=ArtifactName"
        f"{source_arg})",
        params.limit,
    )
    env = {"ClientId": params.client_id, "FlowId": params.flow_id, "ArtifactName": params.artifact}
    if params.source:
        env["SourceName"] = params.source
    try:
        rows = await _query_rows(query, env, limit=params.limit)
        return _format_response("Flow Results", rows, params.response_format)
    except Exception as exc:
        return _format_error(exc)


@mcp.tool(
    name="velociraptor_cancel_flow",
    annotations={"title": "Cancel Velociraptor Flow", "readOnlyHint": False, "destructiveHint": True, "idempotentHint": False, "openWorldHint": True},
)
async def velociraptor_cancel_flow(params: CancelFlowInput) -> str:
    """Cancel a queued or running Velociraptor flow."""
    query = "SELECT cancel_flow(client_id=ClientId, flow_id=FlowId) AS cancelled FROM scope()"
    try:
        rows = await _query_rows(query, {"ClientId": params.client_id, "FlowId": params.flow_id}, limit=1)
        return _format_response("Flow Cancelled", rows, params.response_format)
    except Exception as exc:
        return _format_error(exc)


@mcp.tool(
    name="velociraptor_list_hunts",
    annotations={"title": "List Velociraptor Hunts", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
)
async def velociraptor_list_hunts(params: HuntListInput) -> str:
    """List Velociraptor hunts, or return one hunt when hunt_id is supplied."""
    hunt_arg = "hunt_id=HuntId" if params.hunt_id else ""
    query = _limit_query(f"SELECT * FROM hunts({hunt_arg})", params.limit)
    env = {"HuntId": params.hunt_id} if params.hunt_id else {}
    try:
        rows = await _query_rows(query, env, limit=params.limit)
        return _format_response("Hunts", rows, params.response_format)
    except Exception as exc:
        return _format_error(exc)


@mcp.tool(
    name="velociraptor_create_hunt",
    annotations={"title": "Create Velociraptor Hunt", "readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
)
async def velociraptor_create_hunt(params: CreateHuntInput) -> str:
    """Create a Velociraptor hunt for one or more artifacts.

    The default creates the hunt paused so a human can review scope before launch.
    """
    label_args = ""
    if params.include_labels:
        label_args += ", include_labels=parse_json_array(data=IncludeLabelsJson)"
    if params.exclude_labels:
        label_args += ", exclude_labels=parse_json_array(data=ExcludeLabelsJson)"
    os_arg = ", os=TargetOS" if params.os else ""
    query = (
        "SELECT hunt("
        "description=Description, artifacts=parse_json_array(data=ArtifactsJson), "
        f"spec=parse_json(data=SpecJson), expires=now() + {params.expires_seconds}, "
        f"pause={_bool(params.pause)}"
        f"{label_args}{os_arg}"
        f"{_optional_arg('timeout', params.timeout)}"
        f"{_optional_arg('max_rows', params.max_rows)}"
        f"{_optional_arg('max_bytes', params.max_bytes)}"
        ") AS hunt FROM scope()"
    )
    env = {
        "Description": params.description,
        "ArtifactsJson": _json_env(params.artifacts),
        "SpecJson": _json_env(params.spec),
        "IncludeLabelsJson": _json_env(params.include_labels),
        "ExcludeLabelsJson": _json_env(params.exclude_labels),
        "TargetOS": params.os,
    }
    try:
        rows = await _query_rows(query, env, limit=10)
        return _format_response("Hunt Created", rows, params.response_format)
    except Exception as exc:
        return _format_error(exc)


@mcp.tool(
    name="velociraptor_get_hunt",
    annotations={"title": "Get Velociraptor Hunt", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
)
async def velociraptor_get_hunt(params: HuntInput) -> str:
    """Return details for one Velociraptor hunt."""
    query = "SELECT hunt_info(hunt_id=HuntId) AS hunt FROM scope()"
    try:
        rows = await _query_rows(query, {"HuntId": params.hunt_id}, limit=1)
        return _format_response("Hunt", rows, params.response_format)
    except Exception as exc:
        return _format_error(exc)


@mcp.tool(
    name="velociraptor_list_hunt_flows",
    annotations={"title": "List Velociraptor Hunt Flows", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
)
async def velociraptor_list_hunt_flows(params: HuntFlowsInput) -> str:
    """List client flows launched by a hunt, with paging support."""
    query = (
        "SELECT * FROM hunt_flows("
        f"hunt_id=HuntId, start_row={params.start_row}, limit={params.limit}, "
        f"basic_info={_bool(params.basic_info)})"
    )
    env = {"HuntId": params.hunt_id}
    try:
        rows = await _query_rows(query, env, limit=params.limit)
        return _format_response("Hunt Flows", rows, params.response_format)
    except Exception as exc:
        return _format_error(exc)


@mcp.tool(
    name="velociraptor_get_hunt_results",
    annotations={"title": "Get Velociraptor Hunt Results", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True},
)
async def velociraptor_get_hunt_results(params: HuntResultsInput) -> str:
    """Read aggregated artifact results from all client flows in a hunt."""
    source_arg = ", source=SourceName" if params.source else ""
    query = _limit_query(
        f"SELECT * FROM hunt_results(hunt_id=HuntId, artifact=ArtifactName{source_arg})",
        params.limit,
    )
    env = {"HuntId": params.hunt_id, "ArtifactName": params.artifact}
    if params.source:
        env["SourceName"] = params.source
    try:
        rows = await _query_rows(query, env, limit=params.limit)
        return _format_response("Hunt Results", rows, params.response_format)
    except Exception as exc:
        return _format_error(exc)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
