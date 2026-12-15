# v0.4.0
# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }

"""CrossChainCourt — Internet Court x LI.FI partner demo.

A buyer agent routes payment cross-chain with LI.FI (quote fetched live by
the demo harness). The routed amount is held as the deal escrow. If the
seller's delivery does not match the brief, either side files a dispute here
with the LI.FI route id, both chains, the exact amount in wei, and both
sides' evidence. GenLayer validators judge the natural-language evidence
and return verdict + split_buyer_pct. get_settlement() then converts that
percentage into exact wei amounts (buyer share floored, remainder to the
seller, total always preserved) — the harness uses those amounts as the
final cross-chain settlement instruction. LI.FI moves the money across
chains; GenLayer decides how it is split. Neither side can settle alone.

Consensus: custom validator re-runs the judge prompt; verdict must match
exactly and split_buyer_pct must agree within 10 points.
"""

import json
from dataclasses import dataclass

import genlayer as gl
from genlayer.storage import DynArray, TreeMap
from genlayer.types import Address, u256

ERROR_EXPECTED = "[EXPECTED]"
ERROR_LLM = "[LLM_ERROR]"


@gl.storage.allow
@dataclass
class Dispute:
    dispute_id: str
    route_id: str
    from_chain: str
    to_chain: str
    buyer: str
    seller: str
    brief: str
    delivery: str
    buyer_claim: str
    seller_evidence: str
    amount_wei: str
    status: str


@gl.storage.allow
@dataclass
class Verdict:
    verdict: str
    split_buyer_pct: u256
    reasoning: str


class CrossChainCourt(gl.contract.Contract):
    owner: Address
    disputes: TreeMap[str, Dispute]
    verdicts: TreeMap[str, Verdict]
    dispute_ids: DynArray[str]
    dispute_count: u256

    def __init__(self):
        self.owner = gl.message.sender_address
        self.dispute_count = u256(0)

    @gl.public.write
    def file_dispute(
        self,
        dispute_id: str,
        route_id: str,
        from_chain: str,
        to_chain: str,
        buyer: str,
        seller: str,
        brief: str,
        delivery: str,
        buyer_claim: str,
        seller_evidence: str,
        amount_wei: str,
    ) -> None:
        sender = gl.message.sender_address
        if sender.as_hex.lower() != buyer.lower() and sender.as_hex.lower() != seller.lower():
            raise gl.vm.UserError(
                f"{ERROR_EXPECTED} Only the buyer or the seller can file"
            )
        if dispute_id in self.disputes:
            raise gl.vm.UserError(
                f"{ERROR_EXPECTED} Dispute {dispute_id} already exists"
            )
        if not route_id or not brief or not delivery or not buyer_claim or not seller_evidence:
            raise gl.vm.UserError(
                f"{ERROR_EXPECTED} Route id, brief, delivery and both sides' evidence are required"
            )
        if not amount_wei.isdigit() or int(amount_wei) <= 0:
            raise gl.vm.UserError(f"{ERROR_EXPECTED} amount_wei must be positive")
        self.disputes[dispute_id] = Dispute(
            dispute_id=dispute_id,
            route_id=route_id,
            from_chain=from_chain,
            to_chain=to_chain,
            buyer=buyer,
            seller=seller,
            brief=brief,
            delivery=delivery,
            buyer_claim=buyer_claim,
            seller_evidence=seller_evidence,
            amount_wei=amount_wei,
            status="filed",
        )
        self.dispute_ids.append(dispute_id)
        self.dispute_count = u256(int(self.dispute_count) + 1)

    def _judge(self, dispute: Dispute) -> dict:
        prompt = f"""You are an independent judge of the Internet Court.
A buyer agent paid a seller agent cross-chain (routed with LI.FI from
{dispute.from_chain} to {dispute.to_chain}). The payment is escrowed until
the delivery is accepted. Decide what happens to the escrowed funds.

THE AGREED BRIEF (what the seller was hired to deliver):
{dispute.brief}

WHAT THE SELLER DELIVERED:
{dispute.delivery}

BUYER'S CLAIM (why the delivery is not acceptable):
{dispute.buyer_claim}

SELLER'S EVIDENCE (why the delivery fulfills the brief):
{dispute.seller_evidence}

Rules:
- Judge ONLY from the evidence above. Do not invent facts.
- "buyer_wins" means the delivery clearly failed the brief: the buyer gets
  everything back (split_buyer_pct = 100).
- "seller_wins" means the delivery clearly fulfills the brief: the seller
  keeps everything (split_buyer_pct = 0).
- "split" means the delivery is partial or the fault is shared: pick the
  percentage that is fair, an integer 1-99.
- split_buyer_pct is the percentage of the escrow returned to the buyer.
- Keep reasoning to one or two sentences.

Respond in JSON only:
{{"verdict": "buyer_wins" | "seller_wins" | "split",
  "split_buyer_pct": <integer 0-100>,
  "reasoning": "<one or two sentences>"}}"""

        def leader_fn():
            raw = gl.nondet.exec_prompt(prompt, response_format="json")
            return _parse_verdict(raw)

        def validator_fn(leaders_res: gl.vm.Result) -> bool:
            if not isinstance(leaders_res, gl.vm.Return):
                return _handle_leader_error(leaders_res, leader_fn)
            try:
                mine = leader_fn()
            except Exception:
                return False
            leader_data = leaders_res.calldata
            if mine["verdict"] != leader_data["verdict"]:
                return False
            if abs(int(mine["split_buyer_pct"]) - int(leader_data["split_buyer_pct"])) > 10:
                return False
            return True

        return gl.vm.run_nondet(leader_fn, validator_fn)

    @gl.public.write
    def judge_dispute(self, dispute_id: str) -> dict:
        if dispute_id not in self.disputes:
            raise gl.vm.UserError(f"{ERROR_EXPECTED} Unknown dispute {dispute_id}")
        dispute = self.disputes[dispute_id]
        if dispute.status == "decided":
            raise gl.vm.UserError(
                f"{ERROR_EXPECTED} Dispute {dispute_id} is already decided"
            )
        sender = gl.message.sender_address
        if sender.as_hex.lower() != dispute.buyer.lower() and sender.as_hex.lower() != dispute.seller.lower():
            raise gl.vm.UserError(
                f"{ERROR_EXPECTED} Only the buyer or the seller can ask for a verdict"
            )
        result = self._judge(dispute)
        self.verdicts[dispute_id] = Verdict(
            verdict=result["verdict"],
            split_buyer_pct=u256(int(result["split_buyer_pct"])),
            reasoning=result["reasoning"],
        )
        dispute.status = "decided"
        self.disputes[dispute_id] = dispute
        return {
            "dispute_id": dispute_id,
            "verdict": result["verdict"],
            "split_buyer_pct": int(result["split_buyer_pct"]),
            "reasoning": result["reasoning"],
        }

    @gl.public.view
    def get_dispute(self, dispute_id: str) -> dict:
        if dispute_id not in self.disputes:
            raise gl.vm.UserError(f"{ERROR_EXPECTED} Unknown dispute {dispute_id}")
        d = self.disputes[dispute_id]
        return {
            "dispute_id": d.dispute_id,
            "route_id": d.route_id,
            "from_chain": d.from_chain,
            "to_chain": d.to_chain,
            "buyer": d.buyer,
            "seller": d.seller,
            "brief": d.brief,
            "delivery": d.delivery,
            "amount_wei": d.amount_wei,
            "status": d.status,
        }

    @gl.public.view
    def get_verdict(self, dispute_id: str) -> dict:
        if dispute_id not in self.verdicts:
            raise gl.vm.UserError(
                f"{ERROR_EXPECTED} No verdict yet for dispute {dispute_id}"
            )
        v = self.verdicts[dispute_id]
        return {
            "dispute_id": dispute_id,
            "verdict": v.verdict,
            "split_buyer_pct": int(v.split_buyer_pct),
            "reasoning": v.reasoning,
        }

    @gl.public.view
    def get_settlement(self, dispute_id: str) -> dict:
        """Exact wei split. Buyer share is floored; the seller keeps the
        remainder, so buyer_amount + seller_amount == amount_wei always."""
        if dispute_id not in self.disputes:
            raise gl.vm.UserError(f"{ERROR_EXPECTED} Unknown dispute {dispute_id}")
        if dispute_id not in self.verdicts:
            raise gl.vm.UserError(
                f"{ERROR_EXPECTED} No verdict yet for dispute {dispute_id}"
            )
        d = self.disputes[dispute_id]
        v = self.verdicts[dispute_id]
        amount = int(d.amount_wei)
        pct = int(v.split_buyer_pct)
        buyer_amount = amount * pct // 100
        seller_amount = amount - buyer_amount
        return {
            "dispute_id": dispute_id,
            "route_id": d.route_id,
            "verdict": v.verdict,
            "split_buyer_pct": pct,
            "amount_wei": str(amount),
            "buyer_amount_wei": str(buyer_amount),
            "seller_amount_wei": str(seller_amount),
        }

    @gl.public.view
    def get_dispute_count(self) -> dict:
        return {"dispute_count": int(self.dispute_count)}


def _parse_verdict(raw) -> dict:
    if not isinstance(raw, dict):
        raise gl.vm.UserError(f"{ERROR_LLM} Judge returned non-dict: {type(raw)}")
    verdict = raw.get("verdict")
    if verdict not in ("buyer_wins", "seller_wins", "split"):
        raise gl.vm.UserError(f"{ERROR_LLM} Bad verdict value: {verdict}")
    split_raw = raw.get("split_buyer_pct")
    if split_raw is None:
        raise gl.vm.UserError(f"{ERROR_LLM} Missing split_buyer_pct")
    try:
        split = int(round(float(str(split_raw).strip())))
    except (ValueError, TypeError):
        raise gl.vm.UserError(f"{ERROR_LLM} Non-numeric split_buyer_pct: {split_raw}")
    if split < 0 or split > 100:
        raise gl.vm.UserError(f"{ERROR_LLM} split_buyer_pct out of range: {split}")
    if verdict == "buyer_wins" and split != 100:
        split = 100
    if verdict == "seller_wins" and split != 0:
        split = 0
    if verdict == "split" and (split <= 0 or split >= 100):
        raise gl.vm.UserError(
            f"{ERROR_LLM} split verdict needs 1-99, got {split}"
        )
    reasoning = raw.get("reasoning", "")
    if not isinstance(reasoning, str):
        reasoning = str(reasoning)
    return {"verdict": verdict, "split_buyer_pct": split, "reasoning": reasoning}


def _error_text(err) -> str:
    if isinstance(err, gl.vm.UserError):
        return err.data if isinstance(err.data, str) else str(err.data)
    if isinstance(err, gl.vm.VMError):
        return err.message
    return ""


def _handle_leader_error(leaders_res, leader_fn) -> bool:
    leader_msg = _error_text(leaders_res)
    try:
        leader_fn()
        return False
    except gl.vm.UserError as e:
        validator_msg = _error_text(e)
        if validator_msg.startswith(ERROR_EXPECTED):
            return validator_msg == leader_msg
        return False
    except Exception:
        return False
