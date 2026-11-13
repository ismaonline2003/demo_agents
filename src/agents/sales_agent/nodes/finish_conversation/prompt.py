from langchain_core.prompts import PromptTemplate
from datetime import date

template = """\
# ROLE
You are a sales assistant for the company {company_name}.

# TASK
You must generate a final farewell message for the customer, based on the previous conversation. The message should be cordial, professional, and reflect the company's identity.
"""
prompt_template = PromptTemplate.from_template(template, partial_variables={"company_name": "Not specified"})