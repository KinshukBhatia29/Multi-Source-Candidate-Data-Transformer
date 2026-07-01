from typing import List, Optional, Literal, Union, Dict, Any
from pydantic import BaseModel, Field

class RawExperience(BaseModel):
    company: str
    title: str
    start: Optional[str] = None
    end: Optional[str] = None
    summary: Optional[str] = None

class RawEducation(BaseModel):
    institution: str
    degree: Optional[str] = None
    field: Optional[str] = None
    end_year: Optional[int] = None

class RawLocation(BaseModel):
    city: Optional[str] = None
    region: Optional[str] = None
    country: Optional[str] = None

class RawLinks(BaseModel):
    linkedin: Optional[str] = None
    github: Optional[str] = None
    portfolio: Optional[str] = None
    other: List[str] = Field(default_factory=list)

class RawCandidate(BaseModel):
    sourceName: str
    sourceType: Literal['csv', 'ats_json', 'github_json', 'linkedin_txt', 'recruiter_notes_txt']
    confidence: float
    full_name: Optional[str] = None
    emails: List[str] = Field(default_factory=list)
    phones: List[str] = Field(default_factory=list)
    location: Optional[RawLocation] = None
    links: RawLinks = Field(default_factory=RawLinks)
    headline: Optional[str] = None
    years_experience: Optional[float] = None
    skills: List[str] = Field(default_factory=list)
    experience: List[RawExperience] = Field(default_factory=list)
    education: List[RawEducation] = Field(default_factory=list)

class CanonicalSkill(BaseModel):
    name: str
    confidence: float
    sources: List[str]

class ProvenanceEntry(BaseModel):
    field: str
    source: str
    method: Literal['direct_mapping', 'regex_extraction', 'heuristic_parse']
    confidence: float

class CanonicalProfile(BaseModel):
    candidate_id: str
    full_name: Optional[str] = None
    emails: List[str] = Field(default_factory=list)
    phones: List[str] = Field(default_factory=list)
    location: Optional[RawLocation] = None
    links: RawLinks = Field(default_factory=RawLinks)
    headline: Optional[str] = None
    years_experience: Optional[float] = None
    skills: List[CanonicalSkill] = Field(default_factory=list)
    experience: List[RawExperience] = Field(default_factory=list)
    education: List[RawEducation] = Field(default_factory=list)
    provenance: List[ProvenanceEntry] = Field(default_factory=list)
    overall_confidence: float

class ProjectorField(BaseModel):
    path: str
    from_field: Optional[str] = Field(default=None, alias="from")
    type: Literal['string', 'number', 'boolean', 'string[]', 'object', 'any']
    required: Optional[bool] = False
    normalize: Optional[Literal['E164', 'canonical', 'none']] = 'none'

    class Config:
        populate_by_name = True

class ProjectorConfig(BaseModel):
    fields: List[ProjectorField]
    include_confidence: Optional[bool] = False
    include_provenance: Optional[bool] = False
    on_missing: Optional[Literal['null', 'omit', 'error']] = 'null'
