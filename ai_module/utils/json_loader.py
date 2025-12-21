import json
from pathlib import Path
from typing import Dict, Any, Union

def load_json(source: Union[str, Path, Dict[str, Any]]) -> Dict[str, Any]:
    """
    Load JSON data from a file path, a JSON string, or return the dict if already a dict.
    
    Args:
        source: File path (str/Path), JSON string, or Dict.
    
    Returns:
        Dict: Parsed JSON data.
    """
    if isinstance(source, dict):
        return source
    
    if isinstance(source, (str, Path)):
        # Check if it's a file path that exists
        path_obj = Path(source)
        try:
            if path_obj.exists() and path_obj.is_file():
                with open(path_obj, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except OSError:
            pass # Not a file path or OS error, try parsing as string
        
        # Try parsing as JSON string
        try:
            return json.loads(str(source))
        except json.JSONDecodeError:
            pass
            
    raise ValueError(f"Could not load JSON from source: {str(source)[:100]}...")
