import asyncio
import json

from dataclasses import asdict, is_dataclass

from copilot import CopilotClient


def to_dict(model):

    if is_dataclass(model):
        return asdict(model)

    if hasattr(model, "to_dict"):
        return model.to_dict()

    if hasattr(model, "__dict__"):
        return vars(model)

    return {}


async def main():

    async with CopilotClient(
        mode="coding-agent"
    ) as client:

        models = await client.list_models()

        print("\n========== AVAILABLE COPILOT MODELS ==========\n")

        if not models:
            print("No models available.")
            return

        print(f"Total models: {len(models)}\n")

        for model in models:

            data = to_dict(model)

            capabilities = data.get(
                "capabilities", {}
            ) or {}

            supports = capabilities.get(
                "supports", {}
            ) or {}

            vision = (
                supports.get("vision")
                if isinstance(supports, dict)
                else None
            )

            print(
                f"Model: {data.get('id', 'Unknown')}"
            )

            print(
                f"Name: {data.get('name', 'Unknown')}"
            )

            print(
                f"Vision Supported: {vision}"
            )

            print("-" * 50)


if __name__ == "__main__":
    asyncio.run(main())