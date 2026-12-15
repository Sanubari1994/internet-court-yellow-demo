"""Internet Court x LI.FI demo harness.

1. Fetch a LIVE LI.FI cross-chain quote (ETH -> Arbitrum, 0.01 ETH).
2. File a dispute on CrossChainCourt (GenLayer Studio, chain 61999) with
   the real LI.FI route id and exact amount in wei.
3. GenLayer validators judge the delivery evidence.
4. Read get_settlement(): exact wei split = final settlement instruction.

No real funds move: the LI.FI step is a quote only, the court runs on
Studio testnet. Set LIFI_PROXY=socks5h://127.0.0.1:18080 if the direct
quote endpoint is rate-limited on your IP.
"""
import json
import os
import subprocess
import sys
import time

from genlayer_py import create_account, create_client
from genlayer_py.chains import studionet

KEY_FILE = os.path.expanduser("~/.genlayer-portal/agent-wallet.key")
DEPLOY_FILE = os.path.join(os.path.dirname(__file__), "..", "deploy_result.json")
OUT_FILE = os.path.join(os.path.dirname(__file__), "..", "demo_result.json")
BUYER = "0x843271f08C24308FC45A6A72CB4f9326249911ff"   # Wallet 1 (deal buyer)
AMOUNT_WEI = 10_000_000_000_000_000  # 0.01 ETH


def lifi_quote():
    url = (
        "https://li.quest/v1/quote?fromChain=ETH&toChain=ARB&fromToken=ETH"
        f"&toToken=ETH&fromAmount={AMOUNT_WEI}&fromAddress={BUYER}"
    )
    cmd = ["curl", "-s", "-m", "30"]
    proxy = os.environ.get("LIFI_PROXY")
    if proxy:
        cmd += ["--proxy", proxy]
    cmd.append(url)
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    data = json.loads(out.stdout)
    if "id" not in data:
        raise RuntimeError(f"LI.FI quote failed: {data}")
    return data


def split_amounts(amount_wei: int, split_buyer_pct: int):
    """Mirror of CrossChainCourt.get_settlement math (floor buyer share)."""
    if not 0 <= split_buyer_pct <= 100:
        raise ValueError("split_buyer_pct out of range")
    buyer = amount_wei * split_buyer_pct // 100
    return buyer, amount_wei - buyer


def main():
    quote = lifi_quote()
    route_id = quote["id"]
    tool = quote.get("toolDetails", {}).get("name", quote.get("tool"))
    to_amount = quote.get("estimate", {}).get("toAmount")
    print(f"LI.FI quote live: route={route_id} tool={tool} toAmount={to_amount}")

    contract = json.load(open(DEPLOY_FILE))["receipt"]["data"]["contract_address"]
    account = create_account(open(KEY_FILE).read().strip())
    client = create_client(chain=studionet, account=account)
    print("contract:", contract, "judge caller:", account.address)

    def fees(heavy=False):
        est = client.estimate_transaction_fees({
            "leaderTimeunitsAllocation": 250 if heavy else 125,
            "validatorTimeunitsAllocation": 500 if heavy else 250,
            "executionBudgetPerRound": 100000000000000,
            "totalMessageFees": 0, "appealRounds": 1, "rotations": [1, 1],
        })
        return {"distribution": est["distribution"], "feeValue": est["feeValue"]}

    def write(fn, args, heavy=False):
        tx = client.write_contract(account=account, address=contract,
                                   function_name=fn, args=args, fees=fees(heavy))
        tx = tx.hex() if hasattr(tx, "hex") else str(tx)
        print(f"  {fn} tx:", tx)
        dec = client.wait_for_finalization(tx, retries=60, interval=5000)
        print(f"  {fn}:", dec.get("txExecutionResultName"), dec.get("result_name"))
        if dec.get("txExecutionResultName") != "FINISHED_WITH_RETURN":
            lr = dec["consensus_data"]["leader_receipt"][0]
            raise RuntimeError(f"{fn} failed: {lr.get('result')}")
        return tx

    dispute_id = f"lifi-{int(time.time())}"
    seller = account.address  # demo seller = agent wallet; buyer files via seller side check
    # file_dispute requires sender == buyer or seller; sender is seller here.
    write("file_dispute", [
        dispute_id, route_id, "Ethereum", "Arbitrum", BUYER, seller,
        "Deliver a 300-word market brief on ETH staking yields with at least "
        "3 cited sources, a table of validator APR by provider, and a risk section.",
        "ETH staking yields are around 3 percent. Many providers offer it. "
        "Risks exist. (41 words, no sources, no table, no risk section.)",
        "Delivery is 41 words vs 300 required, zero cited sources, no APR "
        "table and no risk section. It does not fulfill the brief.",
        "The headline yield figure is correct and the topic is covered; "
        "the rest is formatting that can be added in a revision.",
        str(AMOUNT_WEI),
    ])
    write("judge_dispute", [dispute_id], heavy=True)
    verdict = client.read_contract(contract, "get_verdict", args=[dispute_id])
    settlement = client.read_contract(contract, "get_settlement", args=[dispute_id])
    print("verdict:", verdict)
    print("settlement:", settlement)

    result = {
        "lifi_route_id": route_id, "lifi_tool": tool, "lifi_to_amount": to_amount,
        "contract": contract, "dispute_id": dispute_id,
        "verdict": json.loads(verdict) if isinstance(verdict, str) else verdict,
        "settlement": json.loads(settlement) if isinstance(settlement, str) else settlement,
    }
    json.dump(result, open(OUT_FILE, "w"), indent=2, default=str)
    print("saved", OUT_FILE)
    return result


if __name__ == "__main__":
    main()
