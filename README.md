# LLM Council PR Review

[![CI](https://github.com/Royce123882/llm-council-review/actions/workflows/ci.yml/badge.svg)](https://github.com/Royce123882/llm-council-review/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A GitHub Action that sends your PR to multiple AI models in parallel, deduplicates their findings, and posts one clean review with inline comments.

## How It Works

```
User comments "@llm-council-review" on a PR
        |
        v
  GitHub Action triggered
        |
        v
  PR diff sent to all configured LLMs in parallel
  (OpenAI, Gemini, Claude)
        |
        v
  Each LLM returns file-specific, line-level comments
        |
        v
  A consolidator LLM reviews all findings and:
    - Merges comments about the same issue (same file + similar line + same point)
    - Tags comments flagged by multiple reviewers for higher confidence
    - Drops redundant comments, keeps only unique insights
        |
        v
  Single PR review posted with inline comments
```

## Setup

### 1. Add the workflow

Create `.github/workflows/llm-council-review.yml` in your repo:

```yaml
name: LLM Council Review
on:
  issue_comment:
    types: [created]

jobs:
  review:
    if: contains(github.event.comment.body, '@llm-council-review')
    runs-on: ubuntu-latest
    permissions:
      pull-requests: write
      issues: write
    steps:
      - uses: Royce123882/llm-council-review@v1
        with:
          openai_api_key: ${{ secrets.OPENAI_API_KEY }}
          anthropic_api_key: ${{ secrets.ANTHROPIC_API_KEY }}
          gemini_api_key: ${{ secrets.GEMINI_API_KEY }}
```

### 2. Add your API keys

Go to **Settings > Secrets and variables > Actions** in your repo and add at least one:
- `OPENAI_API_KEY`
- `ANTHROPIC_API_KEY`
- `GEMINI_API_KEY`

At least one API key is required. More providers = more perspectives. All three recommended for the full council experience.

### 3. Use it

Comment on any PR:

```
@llm-council-review review this
```

The action will:
1. Post a "reviewing..." status comment
2. Send the diff to all configured LLMs
3. Deduplicate the comments
4. Post a single review with inline comments on the relevant lines

## Configuration

All configuration is done through the action inputs in your workflow file:

| Input | Required | Default | Description |
|---|---|---|---|
| `openai_api_key` | No | | OpenAI API key |
| `gemini_api_key` | No | | Google Gemini API key |
| `anthropic_api_key` | No | | Anthropic API key |
| `openai_model` | No | `gpt-5.2` | OpenAI model to use |
| `gemini_model` | No | `gemini-3.1-pro-preview` | Gemini model to use |
| `anthropic_model` | No | `claude-opus-4-6` | Anthropic model to use |
| `consolidator_provider` | No | `anthropic` | Which LLM deduplicates reviews |
| `temperature` | No | `0.2` | LLM temperature (0.0-1.0). Lower = more deterministic |
| `max_tokens` | No | `4096` | Max tokens in LLM responses. Increase for large PRs |
| `trigger_keyword` | No | `@llm-council-review` | What triggers a review |

At least one LLM provider API key is required.

## How Consolidation Works

When multiple providers are configured, their reviews are passed to a **consolidator LLM** (default: Anthropic) that merges the results. This is an AI-driven process, not rule-based pattern matching — the consolidator uses its own judgment to identify overlapping comments and decide what to keep.

- **Multiple providers:** The consolidator LLM reads all reviews and produces a single deduplicated set of comments. Comments flagged by more than one provider are tagged (e.g., `[Flagged by: openai, gemini]`) to surface higher-confidence findings.
- **Single provider:** Consolidation is skipped entirely — the provider's review is posted as-is, saving an extra LLM call.

Because consolidation is LLM-based, results may vary slightly between runs even for the same input. You can control which provider runs this step with the `consolidator_provider` input.

## License

MIT
