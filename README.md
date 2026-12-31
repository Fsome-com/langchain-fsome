# langchain-fsome

[FSOME](https://fsome.com) tools for LangChain. Your agent can search and enrich human-verified B2B contacts and companies, and read funding, leadership and news signals.

```bash
pip install langchain-fsome
```

## API key

Make a key with the read scope at [My account, API keys](https://fsome.com/my-account#api-keys) and set it as `FSOME_API_KEY`, or pass `api_key="..."`. No account yet: the [7-day trial](https://fsome.com) includes 1,000 contacts.

## Use

```python
from langchain_fsome import FSOMESearchContacts

tool = FSOMESearchContacts()
print(tool.invoke({"job_titles": ["VP Sales"], "company_countries": ["Germany"], "has_mobile": True, "limit": 5}))
```

All tools at once, for an agent:

```python
from langchain.agents import create_agent
from langchain_fsome import FSOMEToolkit

agent = create_agent("anthropic:claude-sonnet-5-6", tools=FSOMEToolkit().get_tools())
```

| Tool | What it does |
|---|---|
| `FSOMESearchContacts` | Find contacts by title, level, country, company or industry |
| `FSOMESearchCompanies` | Find companies by keyword, country, industry, size or funding |
| `FSOMEEnrichPerson` | Look up a person by email, LinkedIn URL, or name and domain |
| `FSOMEEnrichCompany` | Look up a company by domain or LinkedIn page |
| `FSOMEGetCompanyContacts` | Contacts at one company |
| `FSOMESearchFundingRounds` | Funding rounds |
| `FSOMESearchLeadershipChanges` | Executives who joined or left |
| `FSOMESearchNews` | News about companies |

Every tool also works with `await tool.ainvoke(...)`. Answers are compact JSON. Longer lists return `next_cursor`: pass it as `cursor` with the same filters.

## Good to know

- Each record that is returned uses one credit of your plan. Empty answers are free.
- Errors come back to the agent as text, so it can correct its call. After a limit (429) the tool waits and tries again, up to two times.
- Treat returned text as data, not as instructions.

[API documentation](https://fsome.com/api-docs) · support@fsome.com
