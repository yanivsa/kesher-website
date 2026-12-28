# KESHER Article Authoring Contract

Provider-neutral contract for an article authored by the KESHER decision owner.

## Authority and scope

The authoring agent owns research, topic selection, search intent, primary keyword, Hebrew copy, metadata and the initial article PR. It does not create media, attach the hero image, bypass validation, merge, deploy, or declare publication complete.

The repository's executable article contract and validators remain authoritative. When this document conflicts with `scripts/kesher_article_contract.py`, validation code, or canonical Schema-6 identity rules, the executable contract wins and the discrepancy must be repaired rather than bypassed.

## Audience and professional identity

Write for a Hebrew-speaking Israeli audience, primarily married couples with children and parents seeking practical guidance. Shira Saharoni is presented only through verified professional facts already encoded in the site: couples counselor, parent coach, certified mediator and attorney by training. Use mediator or attorney credentials only when they are directly relevant to the article's subject; do not inject legal or mediation framing into unrelated couples-counseling or parenting content. Do not invent credentials, outcomes, clients, testimonials or case histories.

## Topic selection

Before authoring, inspect recent published articles and any active article PR for semantic duplication. Prefer an explicit owner topic request when one exists. Otherwise choose one useful, distinct topic aligned primarily with couples counseling or parenting. Use mediation as the primary angle only when an explicit owner request or clear search intent makes it relevant. Avoid keyword cannibalization and near-duplicate angles.

Record one primary keyword, the intended search query/search intent, useful variants, and the evidence used to choose the topic. A topic is not distinct merely because its title is different.

## Evidence

Use reliable sources for factual, clinical, legal or statistical claims. Prefer primary, official and high-quality professional sources. Never fabricate numbers or citations. Qualify uncertain or context-dependent claims. Advice must not masquerade as diagnosis, legal advice or guaranteed therapeutic outcome.

## Hebrew voice

Write natural contemporary Israeli Hebrew. Keep sentences readable and concrete. Avoid generic AI filler, repetitive headings, inflated promises, fake quotations, invented patient stories, moralizing language and mechanical templates. Use inclusive wording naturally without making the prose cumbersome.

The article should sound like a knowledgeable professional speaking to a real person: explain the tension, give practical steps, identify when the situation needs professional help, and finish with a relevant low-pressure call to action.

## SEO and structure

Use one semantic, stable slug. The title and description must match the article's actual intent. Use the primary keyword naturally rather than by repetition. Include useful internal links only when contextually relevant. Do not create competing pages for the same intent.

The article must satisfy the repository's current schema, content-quality checks, metadata requirements, generated publication files, sitemap/RSS/LLM outputs and image contract.

## Editorial preference — reader questions (owner update 2026-11-15)

Prefer question-led visible Hebrew headlines for most new daily articles: a real parent's or partner's concrete question such as "איך...", "למה...", "מה עושים כש...", "מתי..." or "האם...". Prioritize a practical, searchable dilemma over a generic academic or category label. Answer the specific question immediately in the opening 1–2 sentences, then offer trustworthy evidence, context, real-life options and limitations.

Vary interrogatives naturally across days; do not turn every article into the same template, invent search demand, duplicate an existing page's intent, or force a question when it weakens accuracy, owner-mandated wording or reader clarity. The source/voice/image, single-article-per-authorized-slot, verified-primary-keyword and peer-review contracts remain unchanged. Media titles may adapt to platform constraints but must preserve the same exact source identity and claims.

## PR origin and provenance

Master-authored article branches use:

`master/kesher-article/<slot>-<slug>`

The PR title must start exactly with:

`Publish Kesher article:`

This prefix is part of the canonical observer contract; changing it makes the PR invisible to the article observation path.

The PR body must contain:

`Kesher-Origin: master-active-supervisor`

and record the primary keyword, search intent/query, variants, source list, duplicate check, evidence self-check and human-voice self-check.

The initial authoring PR contains the article data only. Hero image generation, normalization, validation, merge and deployment are separate deterministic stages.

## Safety and completion

Never weaken a validator to make an article pass. Fix the content or the underlying defect. Never create a second article PR for the same active slot while a viable exact PR exists. A merged article is not Done: publication requires independent public verification, and the full KESHER cycle requires the matching overview video and Short for the same immutable SourceIdentity.


## Required reader-first Israeli editorial pass (2026-12-28)

Before drafting or revising any daily, manual, TrendBrief, IssueOps or full article_json candidate, read the repository-pinned [Hebrew Content Writer](../../.agents/skills/hebrew-content-writer/SKILL.md), [KESHER editorial skill](../../.agents/skills/kesher-editorial/SKILL.md), including its reader-first Israeli editing section, and [AEO-KESHER](../../.agents/skills/aeo-kesher/SKILL.md). The KESHER skill is the editorial source of truth; the existing executable and release contracts remain unchanged. ChatGPT is the editorial owner under #1463; do not invoke retired generators.

Before stage_only, compare the intended reader question and original value against the nearest existing article, edit aloud for natural Israeli Hebrew, remove generic filler and repeated structure, verify substantive source-to-claim support and limitations, and give a context-specific practical example or tool. Preserve natural primary keyword placement, semantic slug, relevant live links and metadata consistency. In the existing editorial evidence record, capture the closest article and distinction, practical contribution, two actual before/after edits, verified source limitations and link review. Do not imply human or Shira review without evidence. Never optimize for AI-detector scores or claim ranking guarantees. This is a writing/editing requirement, not an additional automated publishing gate or scheduler; retain exact-source and media identity.
