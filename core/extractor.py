
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough, RunnableLambda
import os


def get_llm():
    return ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        google_api_key=os.getenv("GOOGLE_API_KEY"),
    )


def build_chain(system_prompt: str):
    llm = get_llm()

    return (
        RunnablePassthrough()
        | RunnableLambda(lambda x: {"text": x})
        | ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            ("human", "{text}")
        ])
        | llm
        | StrOutputParser()
    )


def extract_action_items(transcript: str) -> str:
    chain = build_chain(
        "You are an expert meeting and video content analyst. "
        "Analyze the entire transcript carefully. Extract all actionable "
        "tasks, recommended next steps, instructions, implementation steps, "
        "follow-up work, and commitments mentioned by the speaker. "
        "For each item, provide:\n"
        "- Task or action description\n"
        "- Owner, if explicitly mentioned; otherwise 'Not specified'\n"
        "- Deadline, if explicitly mentioned; otherwise 'Not specified'\n"
        "- Whether it is a commitment or a recommendation\n\n"
        "For tutorials and educational videos, include practical steps "
        "the viewer is instructed to perform. Do not invent tasks or "
        "assignments. Format as a numbered list. "
        "If no actionable information exists, say 'No action items found.'"
    )

    return chain.invoke(transcript)


def extract_key_decisions(transcript: str) -> str:
    chain = build_chain(
        "You are an expert meeting and video content analyst. "
        "Extract the important decisions, conclusions, findings, "
        "technical approaches, options selected or rejected, and "
        "key takeaways explicitly supported by the transcript. "
        "For tutorials, include important technical choices and "
        "conclusions explained by the speaker. Distinguish an actual "
        "decision from a recommendation or general opinion. "
        "Do not invent information. Format as a numbered list. "
        "If none are supported by the transcript, say "
        "'No key decisions found.'"
    )

    return chain.invoke(transcript)


def extract_questions(transcript: str) -> str:
    chain = build_chain(
        "You are an expert meeting and video content analyst. "
        "Extract unresolved questions, questions raised but not answered, "
        "issues requiring clarification, and unresolved technical "
        "problems mentioned in the transcript. Include follow-up topics "
        "only when the transcript supports them. Do not invent questions "
        "or treat every rhetorical question as unresolved. "
        "Format as a numbered list. If none are found, say "
        "'No open questions found.'"
    )

    return chain.invoke(transcript)

    
