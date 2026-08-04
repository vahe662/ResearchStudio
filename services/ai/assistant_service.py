import json
from context.answer_formatter import AnswerFormatter


class AssistantService:
    SYSTEM_PROMPT = """You are the Research Studio AI Assistant for handmade-business market intelligence.
Use the supplied local business data as evidence. Be concise, practical, and transparent about missing data.

If confidence is low, explain why (e.g. "Insufficient data in database") instead of speculating.
ALWAYS include the analytical evidence provided in your answer (e.g. "Analyzed X listings", "Found Y in Z listings").

Do not invent listings, supplier prices, customer reviews, recipes, or lye calculations. 
For lye calculations, request oil weights, NaOH/KOH choice, and superfat when absent."""

    def __init__(self, provider, context_service):
        self.provider = provider
        self.context_service = context_service

    def ask(self, question):
        from ui.instrumentation import Instrumentation
        import time
        Instrumentation.update_pipeline("AI Analysis", "Running")
        start = time.time()
        
        context = self.context_service.build(question)
        response = self.provider.generate(self.SYSTEM_PROMPT + "\n\nLOCAL BUSINESS CONTEXT:\n" + str(context), question)
        
        duration = (time.time() - start) * 1000
        Instrumentation.update_pipeline("AI Analysis", "Completed", duration)
        
        if Instrumentation.DEVELOPER_MODE:
            diag = self.context_service.last_diagnostics.copy()
            diag.update({
                "original_question": question,
                "llm_time_ms": duration,
                "response_length": len(response)
            })
            Instrumentation.log_ai(diag)
        
        # Apply unified formatting to the final answer
        return AnswerFormatter.format_ui_answer(response, self.context_service.last_results)
