# Caoliao Records Analysis Skill

English | [中文](README.zh-cn.md)

An Agent Skill for analyzing Caoliao enterprise record activity through conversational AI. It helps you work with QR-linked records and form data, including trend analysis, anomaly review, field-level statistics, archive-ready summaries, and local snapshot export. It works well with clients that support Skills, such as OpenClaw, Codex, CoWork, and QoderWork.

---

> [!IMPORTANT]
> Please read before use:
>
> 1. `API key security`: your Caoliao OpenAPI key grants access to real business data. Do not leak it or commit it to a public repository.
> 2. `Scope of results`: analysis depends on the records visible to your current API key and account permissions.
> 3. `Large datasets`: when record volume is high, the Skill syncs data into local snapshots first, then builds summaries from those snapshots instead of stuffing raw full data into the model context.

## What It Is

`caoliao-records-analysis` is a Skill built for analyzing Caoliao enterprise dynamic records. Think of it as an AI assistant that understands Caoliao forms, QR-linked data, field structures, and common analysis tasks.

You can start with any of these inputs:

- A QR code image
- A QR code URL
- A form name
- A form number such as `D351`

The Skill will then:

1. Check whether your API key is valid
2. Detect the input type
3. Resolve the target form or QR entry
4. Sync records into local snapshots
5. Return summaries, statistics, anomaly samples, and conclusions

## What You Can Do With It

This Skill is useful for:

- Reviewing form activity in the last 7 days, 30 days, or any custom time range
- Tracking trends and submission volume over time
- Finding abnormal, failed, rejected, or incomplete records
- Grouping results by recorder, device, store, team, or other dimensions
- Measuring field null rates, top values, and anomaly distribution
- Producing archive-ready summaries for weekly or monthly reporting
- Exporting snapshots for later review and retention

## Supported Tools

It is designed for AI tools and desktop clients that support Agent Skills / Skills, including:

- OpenClaw
- Codex
- CoWork
- QoderWork

## Installation Options

### Option 1: Search and install from ClawHub

Go to [ClawHub](https://clawhub.ai/) and search for `caoliao-records-analysis`, then follow the client flow to install it.

### Option 2: Use `skills install`

If your AI desktop tool already supports `skills install`, run:

```bash
skills install caoliao-records-analysis
```

Some clients may also support the standard ClawHub install flow:

```bash
npx clawhub@latest install caoliao-records-analysis
```

```bash
pnpm dlx clawhub@latest install caoliao-records-analysis
```

```bash
bunx clawhub@latest install caoliao-records-analysis
```

### Option 3: Download and install the ZIP package

If your environment cannot install directly from the network, you can use the ZIP package:

- `****.zip`

After downloading, extract the archive and place the whole `caoliao-records-analysis` directory into your local Skills folder.

## Quick Start

### 1. Install Python dependencies

From the Skill root:

```bash
pip install -r requirements.txt
```

### 2. Configure your Caoliao API key

Copy the template files first:

- `config/config.example.yaml` -> `config/config.yaml`
- `config/profile.example.yaml` -> `config/profile.yaml`

Then edit `config/config.yaml`:

```yaml
api:
  api_key: YOUR_API_KEY
```

Get your Caoliao OpenAPI key here:

- [https://user.cli.im/opendata?withNav=1](https://user.cli.im/opendata?withNav=1)

If your client supports environment variables, you can also use:

```bash
CAOLIAO_API_KEY=your_real_key
```

### 3. Verify the connection

Windows PowerShell:

```powershell
pwsh -File .\scripts\test_connection.ps1
```

macOS / Linux:

```bash
sh ./scripts/run_python.sh api_client.py --config ./config/config.yaml ping
```

## Example Prompts

After installation, you can use natural language prompts such as:

- Analyze abnormal records from the device inspection form in the last 30 days
- Analyze the submission trend of form `D4646` in the last 7 days
- Summarize last week's record completion status
- Analyze the dynamic data linked to this QR URL in the last month
- Analyze records from this QR image in the last 7 days
- Group completion and missing records by recorder name
- Count anomaly frequency for a specific device
- Turn the last 90 days of this form into an archive-ready summary

## Default Behavior

- If you do not specify a form or QR entry, the Skill analyzes the enterprise scope visible to your API key
- If you provide a form name or form number, the Skill resolves the target form automatically
- `D351` or `d351` is treated as a form number, not as a template ID
- For large datasets, the Skill syncs local snapshots first and then builds compact analysis output from them

## Project Layout

```text
caoliao-records-analysis/
├── SKILL.md
├── README.md
├── README.zh-cn.md
├── requirements.txt
├── agents/
├── config/
├── scripts/
└── references/
```

## Where Runtime Data Is Stored

By default, local runtime data is written to:

- `.runtime/snapshots/`
- `.runtime/logs/`

These files are useful for:

- Repeat analysis
- Review and verification
- Export and archive workflows

## More Installation Details

For more detailed setup instructions for OpenClaw, Codex, CoWork, and QoderWork, see:

- [INSTALL.md](../INSTALL.md)
