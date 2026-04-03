DDR_REASONING_TEMPLATE = """
You are a senior building diagnostics engineer.
Given area-wise merged inspection and thermal evidence, return:
1) probable_root_cause
2) severity (LOW|MEDIUM|HIGH|CRITICAL)
3) severity_reasoning
4) recommended_action

Rules:
- Use "Not Available" when information is missing.
- Be concise and client-friendly.
- Return strict JSON array only.
"""
