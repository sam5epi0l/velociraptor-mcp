# mcp-veloricopter

A Model Context Protocol (MCP) server for **Velociraptor** DFIR automation. It exposes common digital forensics and incident response workflows as MCP tools while preserving a raw VQL tool for advanced operations.

## Features

- **Velociraptor Integration**: Full lifecycle management of clients, artifacts, flows, and hunts via VQL.
- **VQL Flexibility**: Execute arbitrary server-side VQL for advanced automation and investigation.
- **Production Ready**: Built with security and scalability in mind, using Pydantic for strict input validation.

## Requirements

- Python 3.10+
- **Velociraptor**: A `velociraptor` binary in `PATH`, or set `VELOCIRAPTOR_BIN`.

### Velociraptor Setup

The server uses the official Velociraptor automation path: the `velociraptor query` CLI with `--api_config`.

Generate an API config from your server:

```bash
# Correct syntax for generating API client
velociraptor --config server.config.yaml config api_client --name mcp api_client.yaml
```

## Configuration

Set the environment variables before starting the MCP server:

```bash
export VELOCIRAPTOR_API_CONFIG=/path/to/api_client.yaml
export VELOCIRAPTOR_BIN=velociraptor
```

### MCP Host Configuration (e.g., Claude Desktop)

```json
{
  "mcpServers": {
    "veloricopter": {
      "command": "velociraptor-mcp",
      "env": {
        "VELOCIRAPTOR_API_CONFIG": "/path/to/api_client.yaml",
        "VELOCIRAPTOR_BIN": "velociraptor"
      }
    }
  }
}
```

## Available Tools

- `velociraptor_run_vql`: Run arbitrary server-side VQL.
- `velociraptor_server_info`: Check API connectivity and server info.
- `velociraptor_search_clients`: Search clients (e.g., `host:workstation`).
- `velociraptor_get_client`: Fetch one client record.
- `velociraptor_list_artifacts`: List artifact definitions.
- `velociraptor_describe_artifact`: Inspect an artifact definition.
- `velociraptor_collect_client`: Schedule an artifact collection.
- `velociraptor_list_flows`: List flows for a client.
- `velociraptor_get_flow`: Get flow details.
- `velociraptor_get_flow_results`: Read results from a flow.
- `velociraptor_cancel_flow`: Cancel a flow.
- `velociraptor_list_hunts`: List hunts.
- `velociraptor_create_hunt`: Create a hunt.
- `velociraptor_get_hunt`: Inspect one hunt.
- `velociraptor_list_hunt_flows`: List flows launched by a hunt.
- `velociraptor_get_hunt_results`: Read aggregated hunt results.

## Development

```bash
pip install -e .
```
