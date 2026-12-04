import os
from langchain_openai import ChatOpenAI
import psycopg2
import json
from dotenv import load_dotenv
from prompt import SQL_GENERATION_PROMPT, SUMMARY_GENERATION_PROMPT
import datetime

load_dotenv()

DB_URI = os.getenv("POSTGRES_URI", "postgresql://postgres:$martWITCH@localhost:5432/expense_tracker")



conn = psycopg2.connect(
    dsn=DB_URI
)

cursor = conn.cursor()


llm = ChatOpenAI(model="gpt-4.1-mini", temperature=0.0)

def fetch_transactions(user_query: str = ''):

    try:
        if user_query:
            # Generate SQL based on user query
            sql_prompt = SQL_GENERATION_PROMPT.format(user_question=user_query)
            response = llm.invoke(sql_prompt)
            cursor.execute(str(response.content))
            # print("Executing SQL:", str(response.content))
        else:
            cursor.execute("SELECT * FROM transactions")
        transactions = cursor.fetchall()
        # print("Fetched transactions:", transactions)
        return list(transactions)
    except Exception as e:
        print(f"Error occurred while connecting to the database: {e}")
        return []
    


def generate_spending_summary(user_query: str = ''):
    
    transactions = fetch_transactions(user_query)
    # print("Fetched transactions for summary generation:", transactions)
    try:
        summary_prompt = SUMMARY_GENERATION_PROMPT.format(
            user_query=user_query,
            transactions=json.dumps(transactions, default=str, indent=2)
        )
        response = llm.invoke(summary_prompt)
        content = getattr(response, "content", str(response))

        os.makedirs("spending_summaries", exist_ok=True)
        base = f"spending_summaries/spending_summary_{datetime.datetime.utcnow():%Y%m%dT%H%M%SZ}"
        json_path = base + ".json"
        txt_path = base + ".txt"

        try:
            parsed = json.loads(str(content))
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(parsed, f, indent=2, ensure_ascii=False)
            print("Saved JSON summary to", json_path)
        except Exception:
            with open(txt_path, "w", encoding="utf-8") as f:
                f.write(str(content))
            print("Saved text summary to", txt_path)

        return content
    except Exception as e:
        print(f"Error occurred while generating spending summary: {e}")
        return "An error occurred while generating the spending summary."

generate_spending_summary("sumarize the finances for year 2026")

print("Connected to the database successfully!")




 