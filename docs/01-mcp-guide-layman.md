# A Plain-English Guide to MCP (Model Context Protocol)

## 1. What is MCP?

Think of an AI agent (like **Devin**, **GitHub Copilot**, or **Cursor**) as a very smart new teammate sitting at a desk.
By default, that teammate **cannot** see your Oracle database, run your SQL queries, or check your tables.

**MCP (Model Context Protocol)** is like a **universal USB-C port for AI agents**.
Instead of building custom glue code for every single AI tool, you build **one MCP server** (like this `oracle-agent-mcp` project). Any AI tool that speaks MCP can plug into it and instantly use the exact tools you allow—safely and with clear rules.

---

## 2. How Does MCP Work? (Simple Analogy)

Imagine a restaurant:

- **The AI Agent (Devin / Copilot)** is the **customer** who wants an answer ("Which customers failed onboarding?").
- **The MCP Server (`oracle-agent-mcp`)** is the **waiter**. The waiter hands the customer a **menu** of allowed actions (`list_tables`, `execute_select`, `describe_table`, etc.).
- **The Oracle Database** is the **kitchen**. The customer is *never* allowed to walk into the kitchen and accidentally drop a pot (or run `DROP TABLE` / `DELETE`).

Here is what happens step by step:
1. You connect your AI agent to the MCP server.
2. The agent asks: *"What tools are on your menu?"*
3. The MCP server replies with the 14 tool names, what each tool does, and what inputs it needs.
4. When you ask the agent a question, the agent **picks the right tool**, fills in the inputs, and asks the MCP server to run it.
5. The MCP server checks all **safety guardrails**, runs the action against Oracle, and hands the clean result back to the agent.
6. The agent reads the result and explains the answer to you (or calls another tool if it needs more details).

---

## 3. How AI Agents Interact With This Oracle MCP Server

Suppose you tell Devin or Copilot:
> *"Check how function `GET_CLIENT_RISK` works for client ID 1001, and if you don't have permission to run it, figure out the answer anyway."*

Here is how the agent collaborates with the MCP server automatically:
1. Calls **`execute_function`** for `GET_CLIENT_RISK(1001)`.
2. Suppose Oracle says **`ORA-01031: insufficient privileges`**.
3. Our MCP server automatically falls back to reading **`ALL_SOURCE`**, extracts the `SELECT` queries inside the function, and hands them to the agent.
4. The agent reads those queries, runs them safely with **`execute_select`**, computes the answer, and reports back to you—all without ever being able to run `DELETE`, `DROP`, or `TRUNCATE`.

---

## 4. How to Get the Best Out of Agents Using MCP

To turn an AI agent into a reliable database analyst and tester, follow these practices:

1. **Give clear, focused prompts**
   - Good: *"Use `describe_table` on `MY_SCHEMA.CUSTOMERS`, then generate 5 realistic mock rows with `generate_mock_data` where `STATUS = 'ACTIVE'`."*
   - Less effective: *"Fix my database."*
2. **Let the agent discover before querying**
   - Ask the agent to call `list_tables` and `describe_table` first so it never guesses column names.
3. **Keep production strictly read-only**
   - Leave `ALLOW_MOCK_DB_INSERT=false` in `.env` for anything near production.
   - Use `generate_mock_data` to preview SQL/JSON first, and only enable `insert_test_data` for dedicated test/sandbox schemas listed in `MOCK_ALLOWED_SCHEMAS`.
4. **Use the testing loop**
   - Combine `execute_test_scenario` -> `compare_expected_actual` -> `generate_test_report` so the agent produces verifiable Markdown test reports instead of vague summaries.
5. **Check query performance early**
   - Ask the agent to run `analyze_query_performance` on heavy joins before putting a query into application code or a pull request.
