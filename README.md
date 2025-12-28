# Multi-Agent Coder

AI-powered iterative code development with human-in-the-loop review.

## Overview

Multi-Agent Coder orchestrates multiple AI agents (Claude + GPT-4) with human review for iterative problem-solving and code generation.

### Workflow

```
[Approach Phase]
Claude proposes → Human reviews → GPT-4 refines → repeat until finalized

[Code Phase]
Claude implements → Human reviews → GPT-4 refines → repeat until finalized
```

### Roles

1. **Problem Agent (Claude)** - Analyzes problems, proposes approaches/solutions
2. **Human Reviewer** - Reviews, critiques, adds constraints
3. **Refinement Agent (GPT-4)** - Improves/challenges proposals
4. **Orchestrator** - Semi-autonomous controller

## Installation

```bash
pip install -e .
```

## Configuration

Create a `.env` file based on `.env.example`:

```bash
cp .env.example .env
```

Set your API keys:
```
ANTHROPIC_API_KEY=your-anthropic-api-key
OPENAI_API_KEY=your-openai-api-key
```

## Usage

### Start a new session

```bash
mac new "Implement user authentication" --repo ./myproject
```

### Resume a session

```bash
mac resume session_20251228_123456_abc123
```

### List sessions

```bash
mac list
```

### Show configuration

```bash
mac config
```

### Delete a session

```bash
mac delete session_id
```

## License

MIT
