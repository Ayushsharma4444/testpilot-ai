import asyncio

from copilot import CopilotClient

from app.schemas.bug import BugFinding


class BugAnalysisAgent:

    def __init__(self):
        self.model = "auto"

    async def analyze(self, evidence: dict) -> BugFinding:

        prompt = f"""
You are TestPilot AI, an expert software visual QA analyst.

Analyze the following visual difference evidence.

Responsibilities:
1. Identify the bug type.
2. Assign appropriate severity.
3. Explain the visual mismatch.
4. Provide a practical recommendation.
5. Never invent coordinates or measurements.
6. Use only the supplied evidence.

Visual Evidence:

{evidence}

Return a structured BugFinding result.
"""

        # Use authenticated GitHub Copilot CLI credentials
        async with CopilotClient(
            mode="coding-agent"
        ) as client:

            async with await client.create_session(
                model=self.model
            ) as session:

                result = await session.send_and_wait_typed(
                    prompt,
                    BugFinding
                )

                return result


async def main():

    agent = BugAnalysisAgent()

    evidence = {
        "page": "Login",
        "viewport": "1440x900",
        "element": "login_button",

        "expected": {
            "background_color": "#2563EB"
        },

        "actual": {
            "background_color": "#16A34A"
        },

        "location": {
            "x": 600,
            "y": 450,
            "width": 120,
            "height": 44
        },

        "source": "OpenCV comparison"
    }

    result = await agent.analyze(evidence)

    print("\n========== TESTPILOT BUG ANALYSIS ==========\n")

    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    asyncio.run(main())