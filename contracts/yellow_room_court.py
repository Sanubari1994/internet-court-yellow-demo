# v0.4.0
# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }

"""YellowRoomCourt — Internet Court dispute judge for Yellow settlement rooms.

Mission 101 — Internet Court: Partner Demo Lab (GenLayer x Yellow).

Role in the demo
----------------
Two agents (buyer A, seller B) trade inside one Yellow settlement room.
The buyer deposits the payment (e.g. 10 ytest.USD) into the room; the seller
delivers the agreed work off-chain. When they disagree about the delivery,
either side files the dispute here with both sides' evidence plus the room
state. Independent GenLayer validators read the evidence in natural language
and return a verdict as JSON:

    {"verdict": "buyer_wins" | "seller_wins" | "split",
     "split_buyer_pct": <int 0-100>,
     "reasoning": "<one or two sentences>"}

`split_buyer_pct` is the percentage of the room funds returned to the buyer:
100 means the buyer gets everything back, 0 means the seller keeps it all.
The verdict is the ONLY input that decides the final co-signed split of the
Yellow room: GenLayer decides the money, Yellow holds and releases it.
Neither side can settle unilaterally.

Consensus
---------
The judge runs as a nondeterministic call with a custom validator. The
validator independently re-runs the same judge prompt and the two runs must
agree on BOTH money-deciding fields: the `verdict` must match exactly and
`split_buyer_pct` must be within 10 points. The stored split is the leader's
value, accepted only inside that agreed tolerance band.

What this contract does NOT do: it never holds funds itself and never talks
to Yellow. The money stays in the Yellow room; this contract only decides
the split. The demo harness reads the verdict and applies it as the room's
final co-signed allocation.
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
    room_id: str
    buyer: Address
    seller: Address
    brief: str
    delivery: str
    buyer_claim: str
    seller_evidence: str
    amount: str
    status: str


@gl.storage.allow
@dataclass
class Verdict:
    verdict: str
    split_buyer_pct: u256
    reasoning: str


class YellowRoomCourt(gl.contract.Contract):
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
        room_id: str,
        buyer: Address,
        seller: Address,
        brief: str,
        delivery: str,
        buyer_claim: str,
        seller_evidence: str,
        amount: str,
    ) -> None:
        sender = gl.message.sender_address
        if sender != buyer and sender != seller:
            raise gl.vm.UserError(
                f"{ERROR_EXPECTED} Only the buyer or the seller of the room can file"
            )
        if dispute_id in self.disputes:
            raise gl.vm.UserError(
                f"{ERROR_EXPECTED} Dispute {dispute_id} already exists"
            )
        if not brief or not delivery or not buyer_claim or not seller_evidence:
            raise gl.vm.UserError(
                f"{ERROR_EXPECTED} Brief, delivery and both sides' evidence are required"
            )
        self.disputes[dispute_id] = Dispute(
            dispute_id=dispute_id,
            room_id=room_id,
            buyer=buyer,
            seller=seller,
            brief=brief,
            delivery=delivery,
            buyer_claim=buyer_claim,
            seller_evidence=seller_evidence,
            amount=amount,
            status="filed",
        )
        self.dispute_ids.append(dispute_id)
        self.dispute_count = u256(int(self.dispute_count) + 1)

    def _judge(self, dispute: Dispute) -> dict:
        prompt = f"""You are an independent judge of the Internet Court.
Two agents traded a service inside a Yellow settlement room and now disagree
about the delivery. Decide what happens to the escrowed funds.

THE AGREED BRIEF (what the seller was hired to deliver):
{dispute.brief}

WHAT THE SELLER DELIVERED:
{dispute.delivery}

BUYER'S CLAIM (why the delivery is not acceptable):
{dispute.buyer_claim}

SELLER'S EVIDENCE (why the delivery fulfills the brief):
{dispute.seller_evidence}

ESCROWED AMOUNT IN THE ROOM: {dispute.amount}

Rules:
- Judge ONLY from the evidence above. Do not invent facts.
- "buyer_wins" means the delivery clearly failed the brief: the buyer gets
  everything back (split_buyer_pct = 100).
- "seller_wins" means the delivery clearly fulfills the brief: the seller
  keeps everything (split_buyer_pct = 0).
- "split" means the delivery is partial or the fault is shared: pick the
  percentage that is fair, an integer 1-99.
- split_buyer_pct is the percentage of the room funds returned to the buyer.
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
        if sender != dispute.buyer and sender != dispute.seller:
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
            "room_id": d.room_id,
            "buyer": d.buyer,
            "seller": d.seller,
            "brief": d.brief,
            "delivery": d.delivery,
            "buyer_claim": d.buyer_claim,
            "seller_evidence": d.seller_evidence,
            "amount": d.amount,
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
