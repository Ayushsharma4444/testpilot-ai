import asyncio

from copilot import CopilotClient


async def main():

    client = CopilotClient(
        mode="coding-agent",
        observability={
            "log_level": "debug",
        },
    )

    session = None

    try:
        print("Starting Copilot runtime...", flush=True)

        await client.start()

        print("Runtime started successfully.", flush=True)

        auth_status = await client.get_auth_status()
        print(
            f"Authentication: {auth_status.status_message} "
            f"({auth_status.host})",
            flush=True,
        )

        if not auth_status.is_authenticated:
            raise RuntimeError(
                "GitHub Copilot is not authenticated. "
                "Run 'copilot' and complete the login flow."
            )

        session = await client.create_session(
            model="auto",
            tools={
                "available_tools": [],
            },
            events={
                "streaming": True,
            },
        )

        session.on(
            lambda event: print(
                "COPILOT EVENT:",
                event.type,
                flush=True,
            )
        )

        print("Sending test prompt...", flush=True)

        response = await session.send_and_wait(
            "Reply with exactly: OK",
            timeout=120,
        )

        if response is None:
            print("No assistant response received.")

        else:
            print("\nFINAL RESPONSE:")
            print(response.data.content)

    except Exception as exc:
        print("\nCOPILOT ERROR:", repr(exc))
        raise

    finally:
        if session is not None:
            await session.disconnect()

        await client.stop()


if __name__ == "__main__":
    asyncio.run(main())