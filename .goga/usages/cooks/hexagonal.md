# Hexagonal Architecture (Ports & Adapters)

## Purpose

This practice describes the Hexagonal Architecture pattern applied to the adapters
of the Sententia service (API Adapter and MCP Adapter).

## Principle

An Adapter operates at the boundary of the Domain Layer and performs two functions:
1. Translates external requests (HTTP for the API Adapter, MCP Protocol for the MCP Adapter) into Domain Layer calls
2. Converts Domain Layer results (dict/list) into Response Models (Pydantic Models)

The Domain Layer (index, rag, storage) is protocol-agnostic and unaware of Response Models.

## Application

- **API Adapter** (sententia/api/*) — translates HTTP requests into Domain Layer calls, converts results into Pydantic Models
- **MCP Adapter** (sententia/mcp/*) — translates MCP Protocol tool calls into Domain Layer calls, converts results into Pydantic Models

## Duties at the Boundary

Besides routing and data conversion, an adapter owns two duties that belong to the protocol:

- **Request record.** Every request is logged at the protocol boundary — the operation, the parameters without the query text, the number of results, the duration. The record is written through one helper shared by the REST and the MCP adapters, so that both modes write the same record. The Domain Layer logs only its own events and failures; a host that works with the Domain Layer directly gets no record per call.
- **Failure translation.** A failure the adapter expects — a file that is not found, access denied, an unavailable LLM — is returned to the caller in the form the protocol has for it: an HTTP status code for REST (502, 404, 403), a tool error for MCP. An unexpected failure is not translated: the caller receives a generic error, and the details go to the server log.

The application container is not an adapter and holds no domain dependencies. The composing side
hands it a periodic job with its interval and one source of the health report; the container
defines neither the job nor the fields of the report. Health is a built-in capability of the
container — one route with the same report in both modes.

## Rules

- Adapters must not contain Business Logic — only Routing, Data Conversion and the two duties at the boundary
- The Domain Layer must not import types from the Adapter
- Request Models and Response Models belong to the Adapter, not the Domain Layer
- A request record is written by the adapter through the shared helper, never from the Domain Layer
- An expected failure is translated into the error form of the protocol; an unexpected one stays private