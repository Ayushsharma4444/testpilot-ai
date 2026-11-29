import asyncio

from copilot import CopilotClient
from copilot.session_events import AssistantMessageData


class TestPilotCopilot:

    def __init__(self):
        self.client = CopilotClient(mode="coding-agent")

    async def analyze(self, prompt: str) -> str:

        async with self.client:
            async with await self.client.create_session(
                model="auto"
            ) as session:

                response = await session.send_and_wait(prompt)

                if not response:
                    raise RuntimeError("Copilot returned an empty response")

                if isinstance(response.data, AssistantMessageData):
                    return response.data.content

                raise RuntimeError(
                    f"Unexpected Copilot response: {response.data}"
                )


async def main():

    copilot = TestPilotCopilot()

    prompt = """
    You are an AI software testing assistant.

    Explain in 3 bullet points:
    What is visual regression testing?

    Keep the answer concise.
    """

    result = await copilot.analyze(prompt)

    print("\n========== TESTPILOT AI RESPONSE ==========\n")
    print(result)


if __name__ == "__main__":
    asyncio.run(main())