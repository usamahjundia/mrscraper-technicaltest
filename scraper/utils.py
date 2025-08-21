from typing import Type, TypeVar
from pydantic import BaseModel, create_model
from scraper.tasks import SchemaColumn, TypeEnum
from datetime import datetime

typeenum_map = {
    TypeEnum.STRING: str,
    TypeEnum.INT: int,
    TypeEnum.FLOAT: float,
    TypeEnum.DATETIME: datetime
}

def map_datatype_enum(typeenum: TypeEnum, is_list: bool)->type:
    python_type = typeenum_map[typeenum]
    if is_list:
        python_type = list[python_type]
    return python_type

def schema_builder(schema_keys: list[SchemaColumn]) -> Type[BaseModel]:
    kwargs=dict()
    for col in schema_keys:
        key = col.key
        datatype = col.datatype
        is_list = col.is_list
        kwargs[key] = map_datatype_enum(datatype, is_list)
        
    return create_model('DataSchema', **kwargs)