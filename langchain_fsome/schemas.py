"""What each tool accepts, in words a model can follow, and how it becomes a request."""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

Level = Literal["board", "c_level", "vp", "director", "manager", "staff"]
Period = Literal["past30", "past90", "past1y", "past2y", "past5y"]


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _Search(_Input):
    limit: int = Field(10, ge=1, le=100, description="How many records to return. Each record uses one credit.")
    cursor: Optional[str] = Field(None, description="next_cursor of the previous answer, for the next page. Keep the same filters.")

    def _filters(self) -> dict[str, Any]:
        return self.model_dump(exclude_none=True, exclude={"limit", "cursor", "company_id"})

    def to_body(self) -> dict[str, Any]:
        filters = self._filters()
        size = {k: filters.pop(s) for k, s in (("min", "min_employees"), ("max", "max_employees")) if s in filters}
        if size:
            filters["employees"] = size
        return {"filters": filters, "limit": self.limit, **({"cursor": self.cursor} if self.cursor else {})}


class SearchContactsInput(_Search):
    job_titles: Optional[list[str]] = Field(None, description='Job titles, any of them, such as ["VP Sales", "Head of Sales"].')
    levels: Optional[list[Level]] = Field(None, description="Seniority levels, any of them.")
    departments: Optional[list[str]] = Field(None, description='Departments, such as ["Sales"].')
    person_countries: Optional[list[str]] = Field(None, description='Countries the person is in, such as ["Germany"].')
    company_countries: Optional[list[str]] = Field(None, description="Countries of the company.")
    company_domains: Optional[list[str]] = Field(None, description='Company websites, such as ["example.com"].')
    company_names: Optional[list[str]] = Field(None, description="Company names.")
    industries: Optional[list[str]] = Field(None, description='Industries, such as ["Software"].')
    min_employees: Optional[int] = Field(None, ge=0, description="Smallest company size.")
    max_employees: Optional[int] = Field(None, ge=0, description="Largest company size.")
    last_funding_types: Optional[list[str]] = Field(None, description='Last funding round of the company, such as ["series_a"].')
    has_email: Optional[bool] = Field(None, description="True for contacts with a work email.")
    has_mobile: Optional[bool] = Field(None, description="True for contacts with a mobile number.")


class SearchCompaniesInput(_Search):
    keywords: Optional[list[str]] = Field(None, description='What the company does, such as ["robotics"].')
    name: Optional[str] = Field(None, description="Company name.")
    countries: Optional[list[str]] = Field(None, description="Countries of the headquarters.")
    industries: Optional[list[str]] = Field(None, description="Industries.")
    min_employees: Optional[int] = Field(None, ge=0, description="Smallest company size.")
    max_employees: Optional[int] = Field(None, ge=0, description="Largest company size.")
    last_funding_types: Optional[list[str]] = Field(None, description='Last funding round, such as ["series_a"].')
    last_funding_within: Optional[Period] = Field(None, description="When the last funding round was announced.")


class CompanyContactsInput(_Search):
    company_id: int = Field(ge=1, description="FSOME id of the company. The company tools return it as id.")
    job_titles: Optional[list[str]] = Field(None, description="Job titles, any of them.")
    levels: Optional[list[Level]] = Field(None, description="Seniority levels, any of them.")
    departments: Optional[list[str]] = Field(None, description="Departments.")
    has_email: Optional[bool] = Field(None, description="True for contacts with a work email.")
    has_mobile: Optional[bool] = Field(None, description="True for contacts with a mobile number.")


class SearchFundingRoundsInput(_Search):
    company_name: Optional[str] = Field(None, min_length=2, description="Company that raised the money.")
    investment_types: Optional[list[str]] = Field(None, description='Round types, such as ["seed", "series_a"].')
    announced_within: Optional[Period] = Field(None, description="When the round was announced.")
    company_countries: Optional[list[str]] = Field(None, description="Countries of the company.")


class SearchLeadershipChangesInput(_Search):
    changes: Optional[list[Literal["joined", "left"]]] = Field(None, description="Whether the person joined or left.")
    title: Optional[str] = Field(None, min_length=2, description='Words in the title, such as "chief revenue".')
    company_name: Optional[str] = Field(None, min_length=2, description="Company name.")
    company_countries: Optional[list[str]] = Field(None, description="Countries of the company.")
    changed_within: Optional[Period] = Field(None, description="When the change happened.")


class SearchNewsInput(_Search):
    title: Optional[str] = Field(None, min_length=3, description="Words in the headline.")
    publisher: Optional[str] = Field(None, min_length=2, description="Publisher.")
    published_within: Optional[Period] = Field(None, description="When the article was published.")


class EnrichPersonInput(_Input):
    email: Optional[str] = Field(None, description="Work email.")
    linkedin_url: Optional[str] = Field(None, description="LinkedIn profile URL.")
    name: Optional[str] = Field(None, description="Full name. Needs domain as well.")
    domain: Optional[str] = Field(None, description="Website domain of the person's company. Needs name as well.")

    @model_validator(mode="after")
    def _enough(self) -> "EnrichPersonInput":
        if not (self.email or self.linkedin_url or (self.name and self.domain)):
            raise ValueError("Give an email, a linkedin_url, or a name together with a domain.")
        return self

    def to_body(self) -> dict[str, Any]:
        return {**self.model_dump(exclude_none=True), "allow_empty": True}


class EnrichCompanyInput(_Input):
    domain: Optional[str] = Field(None, description='Website domain, such as "example.com".')
    linkedin_url: Optional[str] = Field(None, description="LinkedIn company page URL.")

    @model_validator(mode="after")
    def _enough(self) -> "EnrichCompanyInput":
        if not (self.domain or self.linkedin_url):
            raise ValueError("Give a domain or a linkedin_url.")
        return self

    def to_body(self) -> dict[str, Any]:
        return {**self.model_dump(exclude_none=True), "allow_empty": True}


_COST = " Uses one credit per record that is returned; an empty answer is free."

SPECS: dict[str, tuple[str, str, type[_Input], str]] = {
    "SearchContacts": ("fsome_search_contacts", "Find B2B contacts by job title, seniority, country, company or industry. Returns name, title, work email, mobile and company." + _COST, SearchContactsInput, "/api/v2/contacts/search"),
    "SearchCompanies": ("fsome_search_companies", "Find companies by keyword, country, industry, size or last funding round. Returns name, website, size and funding." + _COST, SearchCompaniesInput, "/api/v2/companies/search"),
    "EnrichPerson": ("fsome_enrich_person", "Look up one person by work email, LinkedIn profile, or name and company domain. Returns found: false when FSOME has no match." + _COST, EnrichPersonInput, "/api/v2/contacts/enrich"),
    "EnrichCompany": ("fsome_enrich_company", "Look up one company by website domain or LinkedIn page. Returns its id, size, headquarters and funding, or found: false." + _COST, EnrichCompanyInput, "/api/v2/companies/enrich"),
    "GetCompanyContacts": ("fsome_get_company_contacts", "Get contacts who work at one company, by its FSOME company id. Use fsome_enrich_company first to get the id." + _COST, CompanyContactsInput, "/api/v2/companies/{company_id}/contacts"),
    "SearchFundingRounds": ("fsome_search_funding_rounds", "Find funding rounds by company, round type, date or country. Returns amount, date and lead investors." + _COST, SearchFundingRoundsInput, "/api/v2/funding_rounds/search"),
    "SearchLeadershipChanges": ("fsome_search_leadership_changes", "Find executives and board members who joined or left a company. Returns person, title, company and date." + _COST, SearchLeadershipChangesInput, "/api/v2/leadership_changes/search"),
    "SearchNews": ("fsome_search_news", "Find news about companies, by headline, publisher or date. Returns headline, publisher, date and link." + _COST, SearchNewsInput, "/api/v2/news/search"),
}


def build_request(spec: str, values: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """The path and body for one tool call."""
    _, _, model, path = SPECS[spec]
    data = model(**{k: v for k, v in values.items() if v is not None})
    return path.replace("{company_id}", str(getattr(data, "company_id", ""))), data.to_body()  # type: ignore[attr-defined]
