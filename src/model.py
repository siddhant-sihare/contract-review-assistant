from pydantic import BaseModel, Field


class Evidence(BaseModel):
    """Evidence for one clause: the reasoning, the exact quote from the contract, and whether the clause was found."""

    reasoning: str = Field(
        description="A brief explanation of your answer with evidence"
    )
    supporting_quote: str | None = Field(
        default=None,
        description="A sentence from the contract that states the clause. Copy it exactly as written, with no rewording and shortening. "
        "Use null if contract doesn't state the clause",
    )
    found: bool = Field(
        description="True if contract states the clause, and False if it doesn't state the clause"
    )


class ContractScreening(BaseModel):
    """Key details and clause checks extracted from one commercial contract."""

    parties_evidence: Evidence = Field(description="The sentence that names the party")
    parties: list[str] = Field(
        description="The company or the people who signed the contract. Give the list of "
        "party names (person or company) only found in contract. Give empty list only when contract doesn't state any party names"
    )

    governing_law_evidence: Evidence = Field(
        description="The sentence that states which state or country whose law governs the contract"
    )
    governing_law: str | None = Field(
        default=None,
        description="The state or country whose law governs the contract. Give only state or country name and do not give whole sentence. "
        "Use null if contract doesn't state a governing law",
    )

    agreement_date_evidence: Evidence = Field(
        description="The sentence that names date the contract was signed on"
    )
    agreement_date: str | None = Field(
        default=None,
        description="A date that is stated as the date the agreement was made, signed or dated. A date on which the term merely begins ,"
        "without being stated as the date of the agreement, does not count. A date with blank parts, such as ‘____, 2000’, "
        "still counts and is copied as written",
    )

    expiration_date_evidence: Evidence = Field(
        description="The sentence that says how long the first term of the whole contract lasts, or the date it ends. "
        "Renewals do not matter here, only the first term. In the reasoning, say which one the sentence is: "
        "(a) the date the whole contract ends, or how long it lasts, "
        "(b) the end of only one party’s duties, "
        "(c) a right to cancel if something does not happen by a date. "
        "Set found to True only for (a). For (b) or (c), set found to False and set the quote to null."
    )
    expiration_date: str | None = Field(
        default=None,
        description="The sentence that states when the whole agreement ends, either as a date or as a length of time "
        "(for example 'for five years from Effective Date'). A sentence that ends only one party's obligation "
        "or let's a party terminate if some condition is not met by certain date, does not count",
    )

    renewal_term_evidence: Evidence = Field(
        description="The sentence that says the contract continues for another term after the first term ends. "
        "In the reasoning, say which one the sentence is: "
        "(a) the contract renews or extends by itself, even if there are conditions, for example unless a party gives notice,"
        "(b) one party alone can choose to renew or extend it, "
        "(c) renewal or extension is possible only if both parties agree, "
        "(d) something else. "
        "If the contract has both (c) and (a) or (b), choose (a) or (b). Set found to True for (a) or (b). For (c) or (d), set found to False and set the quote to null."
    )
    renewal_term: str | None = Field(
        default=None,
        description="The length of the new term, copied as written, for example ‘one (1) year’. Null if found is False or no length is given.",
    )

    termination_for_convenience: Evidence = Field(
        description="The sentence that lets a party end the whole contract without giving a reason, right away or after notice. "
        "In the reasoning, say which one the sentence is:"
        "(a) a party can end the contract at any time or for any reason, with or without notice, "
        "(b) a party can end it only because of a specific event or failure, for example a breach, a missed date or an unmet condition, "
        "(c) something else. "
        "Set found to True only for (a). For (b) or (c), set found to False and set the quote to null."
    )

    cap_on_liability: Evidence = Field(
        description="The sentence that limits how much one party can owe the other if it breaches the contract or a claim is made. "
        "In the reasoning, say which one the sentence is: "
        "(a) a maximum amount, "
        "(b) an exclusion of certain kinds of damages, such as consequential, indirect or lost-profit damages, "
        "(c) something else, for example a sentence that excuses a party because of an event, or one that keeps or adds remedies. "
        "Set found to True for (a) or (b). For (c), set found to False and set the quote to null."
    )

    non_compete: Evidence = Field(
        description="The sentence that stops a party from competing with the other party, from working "
        "with or helping the other party’s competitors, or from operating in a certain area, business or technology. "
        "In the reasoning, say which one the sentence is: "
        "(a) a ban on competing, or a ban on working with, helping or supplying the other party’s competitors, "
        "(b) a promise to buy only from, or sell only to, this party, "
        "(c) a rule about taking or disturbing customers, "
        "(d) something else. "
        "Set found to True only for (a). For (b), (c) or (d), set found to False and set the quote to null."
    )
