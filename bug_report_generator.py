import json
import httpx
import re
import pandas as pd
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

# 1. Setup Models
client = httpx.Client(verify=False)
llm = ChatOpenAI(
    base_url='https://genailab.tcs.in',
    model="azure_ai/genailab-maas-DeepSeek-V3-0324", 
    api_key="sk-eRh-4hoLVISYmhl_mcXG2A", # REPLACE THIS WITH YOUR ACTUAL KEY
    http_client=client,
    temperature=0.1
)

def clean_and_parse_json(content):
    """
    Robustly extracts JSON from LLM response, handling Markdown code blocks
    and 'thinking' traces.
    """
    # 1. Remove Markdown code blocks (e.g., ```json ... ```)
    content = re.sub(r'```json\s*', '', content)
    content = re.sub(r'```\s*$', '', content)
    
    # 2. Attempt to find the first '{' and last '}'
    start = content.find('{')
    end = content.rfind('}')
    
    if start != -1 and end != -1:
        json_str = content[start:end+1]
        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            print(f"JSON Decode Error: {e}")
            return None
    return None

def batch_triage_processor():
    # Load all necessary data
    try:
        with open('modules.json', 'r') as f:
            modules = json.load(f)
        with open('new_bugs.json', 'r') as f:
            incoming_bugs = json.load(f)
        with open('bug_reports.json', 'r') as f:
            history = json.load(f)
    except FileNotFoundError as e:
        print(f"❌ File not found: {e}")
        return pd.DataFrame()

    # Prepare Context
    module_graph = json.dumps(modules, indent=2)
    
    results = []
    print(f"🕵️  Agent starting triage for {len(incoming_bugs)} reports...\n")

    # Define Prompt
    prompt = ChatPromptTemplate.from_template("""
    SYSTEM: You are an AI Lead Developer.
    CONTEXT:
    Dependency Graph: {modules}
    
    NEW BUG:
    ID: {id}
    Title: {title}
    Description: {desc}
    Affected Users: {users}
    Environment: {env}
    Feedback: {feedback}

    TASK:
    1. Create a 1-sentence Developer Summary.
    2. Assign a Priority Tag (Critical/High/Medium/Low).
    3. Calculate a Risk Score (1-100) based on dependencies.
    
    IMPORTANT: RETURN ONLY RAW JSON. NO MARKDOWN. NO THINKING TEXT.
    Structure:
    {{
        "bug_id": "{id}",
        "summary": "...",
        "priority": "...",
        "risk_score": 0,
        "impact_analysis": "..."
    }}
    """)

    for bug in incoming_bugs:
        # Simple RAG simulation (take first 2 matches from same module)
        past_similar = [b for b in history if b.get('module_id') == bug.get('module_id')][:2]
        
        chain = prompt | llm | StrOutputParser()
        
        try:
            response_str = chain.invoke({
                "modules": module_graph,
                "history": json.dumps(past_similar),
                "id": bug['bug_id'],
                "title": bug['title'],
                "desc": bug['description'],
                "users": bug['affected_users_count'],
                "env": bug['environment'],
                "feedback": bug.get('user_feedback', 'None')
            })
            
            # Use the robust cleaner
            analysis = clean_and_parse_json(response_str)
            
            if analysis:
                results.append(analysis)
                print(f"✅ Processed {bug['bug_id']} -> {analysis.get('priority', 'Unknown')}")
            else:
                print(f"⚠️ Failed to parse JSON for {bug['bug_id']}")
                print(f"Raw Output: {response_str[:100]}...") # Debug print

        except Exception as e:
            print(f"❌ API Error processing {bug['bug_id']}: {e}")

    # Output Handling
    if not results:
        print("\n❌ No results generated. Check API key and model availability.")
        return pd.DataFrame()

    df = pd.DataFrame(results)
    
    # Ensure columns exist even if some records miss them
    expected_cols = ['bug_id', 'priority', 'risk_score', 'summary']
    for col in expected_cols:
        if col not in df.columns:
            df[col] = "N/A"
            
    df.to_csv('triaged_bugs_report.csv', index=False)
    print("\n📁 Triage complete! 'triaged_bugs_report.csv' is ready for export.")
    print(df[expected_cols])
    return df

if __name__ == "__main__":
    batch_triage_processor()