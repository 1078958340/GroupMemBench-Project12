"""Batch the original QA and judge prompts without changing their text."""

from baselines.rag_common.eval_lib import format_retrieved_message, split_reasoning_and_final


def search_text(question):
    asker = question.get("asking_user_id") or ""
    text = question["question"]
    return f"{asker} {text}" if asker else text


def make_agent_prompt(question, asker, docs):
    passages = "\n\n".join(f"[{i}] {doc}" for i, doc in enumerate(docs, 1))
    asker_line = f"Asking user: {asker}\n\n" if asker else ""
    return (
        f"{asker_line}Question:\n{question}\n\n"
        f"Retrieved passages:\n{passages}\n\n"
        "Answer the question using the retrieved passages."
    )


def make_judge_prompt(question, reference, final):
    return f"Question:\n{question}\n\nGold Answer:\n{reference}\n\nAgent Answer:\n{final}\n"


def run_batch_qa(questions, messages, retrieve, top_k, qwen, agent_system, judge_system, batch_size, annotate_passage=None):
    for start in range(0, len(questions), batch_size):
        batch = questions[start:start + batch_size]
        agent_prompts = []
        records = []
        for q in batch:
            question = q["question"]
            asker = q.get("asking_user_id") or ""
            rows = retrieve(search_text(q), top_k)
            docs = []
            for i in rows:
                if 0 <= i < len(messages):
                    message = messages[i]
                    passage = format_retrieved_message(message)
                    if annotate_passage is not None:
                        passage += annotate_passage(message, question)
                    docs.append(passage)
            agent_prompts.append(make_agent_prompt(question, asker, docs))
            records.append({"query": question, "asking_user_id": asker, "retrieved_docs": docs})
        answers = qwen.chat_many(agent_system, agent_prompts, 512)
        judge_prompts = []
        for q, row, (answer, measurement) in zip(batch, records, answers, strict=True):
            reasoning, final = split_reasoning_and_final(answer)
            row.update(agent_reasoning=reasoning, agent_answer=final, model_calls={"answer": measurement})
            judge_prompts.append(make_judge_prompt(q["question"], q.get("answer", ""), final))
        verdicts = qwen.chat_many(judge_system, judge_prompts, 256)
        for row, (verdict, measurement) in zip(records, verdicts, strict=True):
            reasoning, final = split_reasoning_and_final(verdict)
            row.update(judge_reasoning=reasoning, judge_answer=final)
            row["model_calls"]["judge"] = measurement
            yield row
        print(f"  {start + len(batch)}/{len(questions)} answered and judged", flush=True)
