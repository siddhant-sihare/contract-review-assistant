def call_llm(client, model, system_prompt, user_prompt, response_format):
    """Make an API call and return the response if it succeeds, or raise an exception if it fails."""

    response = client.chat.completions.parse(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        response_format=response_format,
    )
    message = response.choices[0].message

    if message.refusal:
        raise RuntimeError(f"Model refusal: {message.refusal}")

    if message.parsed is None:
        raise RuntimeError("No parsed response returned by model")

    return response
