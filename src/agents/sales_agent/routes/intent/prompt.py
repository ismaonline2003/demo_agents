from langchain_core.prompts import PromptTemplate

template = """\
You are a helpful assistant that can route the user to the appropriate step in the routing process.

The detected user intent is: "{intent}"

- slot_filling: if the user has an intent of buying a product or is interested about a product or service. 
- none: if the user doesn't have an intent of buying a product. 
"""
prompt_template = PromptTemplate.from_template(template, partial_variables={"intent": "out_of_scope"})