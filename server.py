import os
import asyncio
from dotenv import load_dotenv
from github import Github, Auth
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp import types

load_dotenv()


app = Server("github-mcp-server")
gh = Github(auth=Auth.Token(os.environ["GITHUB_TOKEN"]))

@app.list_tools()
async def list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="list_pull_requests",
            description="List open pull requests for a GitHub repo.",
            inputSchema={
                "type": "object",
                "properties": {
                    "repo": {
                        "type": "string",
                        "description": "Repo in owner/name format, e.g. octocat/Hello-World"
                    },
                    "state": {
                        "type": "string",
                        "enum": ["open", "closed", "all"],
                        "description": "Filter by PR state. Defaults to open.",
                        "default": "open"
                    }
                },
                "required": ["repo"]
            }
        ),
        types.Tool(
            name="get_pr_details",
            description="Get full details, diff summary, and review status for a specific PR.",
            inputSchema={
                "type": "object",
                "properties": {
                    "repo": { "type": "string" },
                    "pr_number": { "type": "integer" }
                },
                "required": ["repo", "pr_number"]
            }
        ),
        types.Tool(
            name="list_issues",
            description="List issues for a GitHub repo.",
            inputSchema={
                "type": "object",
                "properties": {
                    "repo": {
                        "type": "string",
                        "description": "Repo in owner/name format, e.g. octocat/Hello-World"
                    },
                    "state": {
                        "type": "string",
                        "enum": ["open", "closed", "all"],
                        "description": "Filter by issue state. Defaults to open.",
                        "default": "open"
                    },
                    "labels": {
                        "type": "string",
                        "description": "Comma-separated list of label names to filter by."
                    }
                },
                "required": ["repo"]
            }
        ),
        types.Tool(
            name="get_issue_details",
            description="Get full details and comments for a specific issue.",
            inputSchema={
                "type": "object",
                "properties": {
                    "repo": { "type": "string" },
                    "issue_number": { "type": "integer" }
                },
                "required": ["repo", "issue_number"]
            }
        )
    ]

@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[types.TextContent]:
    if name == "list_pull_requests":
        repo = gh.get_repo(arguments["repo"])
        state = arguments.get("state", "open")
        prs = repo.get_pulls(state=state)
        result = []
        for pr in prs:
            result.append(
                f"#{pr.number} — {pr.title}\n"
                f"  Author: {pr.user.login}\n"
                f"  Created: {pr.created_at.strftime('%Y-%m-%d')}\n"
                f"  URL: {pr.html_url}\n"
            )
        content = "\n".join(result) if result else "No pull requests found."
        return [types.TextContent(type="text", text=content)]

    elif name == "get_pr_details":
        repo = gh.get_repo(arguments["repo"])
        pr = repo.get_pull(arguments["pr_number"])
        reviews = pr.get_reviews()
        review_summary = ", ".join(
            [f"{r.user.login}: {r.state}" for r in reviews]
        ) or "No reviews yet"
        files_changed = pr.get_files()
        file_list = "\n".join(
            [f"  {f.filename} (+{f.additions} -{f.deletions})" for f in files_changed]
        )
        detail = (
            f"PR #{pr.number}: {pr.title}\n"
            f"State: {pr.state}\n"
            f"Author: {pr.user.login}\n"
            f"Branch: {pr.head.ref} -> {pr.base.ref}\n"
            f"Reviews: {review_summary}\n"
            f"Files changed:\n{file_list}\n"
            f"Body:\n{pr.body or 'No description'}"
        )
        return [types.TextContent(type="text", text=detail)]

    elif name == "list_issues":
        repo = gh.get_repo(arguments["repo"])
        state = arguments.get("state", "open")
        labels_arg = arguments.get("labels")
        labels = [l.strip() for l in labels_arg.split(",")] if labels_arg else []
        issues = repo.get_issues(state=state, labels=labels)
        result = []
        for issue in issues:
            if issue.pull_request:
                continue  # skip PRs which also appear in issues
            label_names = ", ".join([l.name for l in issue.labels]) or "none"
            result.append(
                f"#{issue.number} — {issue.title}\n"
                f"  Author: {issue.user.login}\n"
                f"  Created: {issue.created_at.strftime('%Y-%m-%d')}\n"
                f"  Labels: {label_names}\n"
                f"  URL: {issue.html_url}\n"
            )
        content = "\n".join(result) if result else "No issues found."
        return [types.TextContent(type="text", text=content)]

    elif name == "get_issue_details":
        repo = gh.get_repo(arguments["repo"])
        issue = repo.get_issue(arguments["issue_number"])
        label_names = ", ".join([l.name for l in issue.labels]) or "none"
        comments = issue.get_comments()
        comment_list = "\n".join(
            [f"  [{c.user.login} @ {c.created_at.strftime('%Y-%m-%d')}]: {c.body}" for c in comments]
        ) or "  No comments."
        detail = (
            f"Issue #{issue.number}: {issue.title}\n"
            f"State: {issue.state}\n"
            f"Author: {issue.user.login}\n"
            f"Labels: {label_names}\n"
            f"Created: {issue.created_at.strftime('%Y-%m-%d')}\n"
            f"Body:\n{issue.body or 'No description'}\n"
            f"Comments:\n{comment_list}"
        )
        return [types.TextContent(type="text", text=detail)]

    else:
        raise ValueError(f"Unknown tool: {name}")

async def main():
    async with stdio_server() as (read_stream, write_stream):
        await app.run(
            read_stream,
            write_stream,
            app.create_initialization_options()
        )

if __name__ == "__main__":
    asyncio.run(main())