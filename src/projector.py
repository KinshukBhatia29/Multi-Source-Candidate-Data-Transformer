import re
from typing import Any, Dict, List, Optional, Type
from pydantic import BaseModel, create_model, ValidationError
from .models import CanonicalProfile, ProjectorConfig, ProjectorField
from .normalizer import normalize_phone, normalize_skill

def get_value_at_path(obj: Any, path: str) -> Any:
    if obj is None or not path:
        return None

    # Handle array projections like "skills[].name"
    if '[].' in path:
        array_key, field_key = path.split('[].', 1)
        array_val = get_value_at_path(obj, array_key)
        if isinstance(array_val, list):
            results = []
            for item in array_val:
                val = get_value_at_path(item, field_key)
                if val is not None:
                    results.append(val)
            return results
        return None

    # Handle standard dotted segment
    segments = path.split('.')
    current = obj

    for segment in segments:
        if current is None:
            return None

        # Check for array index access like "emails[0]"
        array_match = re.match(r'^(\w+)\[(\d+)\]$', segment)
        if array_match:
            key = array_match.group(1)
            index = int(array_match.group(2))
            
            # Retrieve array from object (handle dict, Pydantic, or object attributes)
            arr = None
            if isinstance(current, dict):
                arr = current.get(key)
            elif isinstance(current, BaseModel):
                arr = getattr(current, key, None)
            else:
                arr = getattr(current, key, None)

            if isinstance(arr, list) and index < len(arr):
                current = arr[index]
            else:
                return None
        else:
            if isinstance(current, dict):
                current = current.get(segment)
            elif isinstance(current, BaseModel):
                current = getattr(current, segment, None)
            else:
                current = getattr(current, segment, None)

    return current

def build_pydantic_schema(config: ProjectorConfig) -> Type[BaseModel]:
    fields_spec: Dict[str, Any] = {}

    for field in config.fields:
        # Determine python type
        py_type = Any
        if field.type == 'string':
            py_type = str
        elif field.type == 'number':
            py_type = float
        elif field.type == 'boolean':
            py_type = bool
        elif field.type == 'string[]':
            py_type = List[str]
        elif field.type == 'object':
            py_type = Dict[str, Any]

        if not field.required:
            py_type = Optional[py_type]
            fields_spec[field.path] = (py_type, None)
        else:
            fields_spec[field.path] = (py_type, ...)

    if config.include_confidence:
        fields_spec['overall_confidence'] = (float, ...)
    if config.include_provenance:
        fields_spec['provenance'] = (List[Dict[str, Any]], ...)

    # Build Pydantic dynamic model
    return create_model('ProjectedProfile', **fields_spec)

def project_profile(profile: CanonicalProfile, config: ProjectorConfig) -> Dict[str, Any]:
    projected: Dict[str, Any] = {}
    on_missing = config.on_missing or 'null'

    for field in config.fields:
        from_path = field.from_field or field.path
        val = get_value_at_path(profile, from_path)

        # Throw error if required field is missing
        is_missing = val is None or (isinstance(val, list) and len(val) == 0)
        if field.required and is_missing:
            raise ValueError(f"Required field '{field.path}' (mapped from '{from_path}') is missing for candidate {profile.full_name or profile.candidate_id}")

        # Normalization
        if val is not None:
            if field.normalize == 'E164':
                if isinstance(val, list):
                    val = [normalize_phone(v) for v in val if normalize_phone(v) is not None]
                else:
                    val = normalize_phone(val)
            elif field.normalize == 'canonical':
                if isinstance(val, list):
                    val = [normalize_skill(v) for v in val if v]
                else:
                    val = normalize_skill(val)

        # Convert Pydantic sub-models to dictionaries to allow dict validation
        if isinstance(val, BaseModel):
            val = val.model_dump()
        elif isinstance(val, list):
            val = [v.model_dump() if isinstance(v, BaseModel) else v for v in val]

        # Check missing policy
        is_missing = val is None or (isinstance(val, list) and len(val) == 0)
        if is_missing:
            if on_missing == 'error':
                raise ValueError(f"Field '{field.path}' is missing and policy is set to error.")
            elif on_missing == 'omit':
                continue
            else:
                projected[field.path] = None
        else:
            projected[field.path] = val

    # Include root details if configured
    if config.include_confidence:
        projected['overall_confidence'] = profile.overall_confidence
    if config.include_provenance:
        projected['provenance'] = [p.model_dump() for p in profile.provenance]

    # Validate output against dynamic Pydantic schema
    schema = build_pydantic_schema(config)
    try:
        validated_model = schema(**projected)
        return validated_model.model_dump()
    except ValidationError as e:
        raise ValueError(f"Validation failed for projected profile of {profile.full_name}: {e}")
