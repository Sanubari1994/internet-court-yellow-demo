import json, os
from genlayer_py import create_account, create_client
from genlayer_py.chains import studionet
base=os.path.dirname(os.path.abspath(__file__))
account=create_account(open(os.path.expanduser("~/.genlayer-portal/agent-wallet.key")).read().strip())
print("deployer",account.address)
assert account.address.lower()=="0x95d63947a0f8024abc59b6d2c16c4bb776a2ca87"
client=create_client(chain=studionet,account=account)
bal=client.get_balance(account.address); print("balance GEN",bal/10**18)
if bal<10*10**18:
    client.fund_account(account.address,100*10**18); print("funded")
est=client.estimate_transaction_fees({"leaderTimeunitsAllocation":125,"validatorTimeunitsAllocation":250,"executionBudgetPerRound":100000000000000,"totalMessageFees":0,"appealRounds":1,"rotations":[1,1]})
fees={"distribution":est["distribution"],"feeValue":est["feeValue"]}
code=open(os.path.join(base,"contracts/cross_chain_court.py")).read()
tx=client.deploy_contract(code,account=account,fees=fees)
tx=tx.hex() if hasattr(tx,"hex") else str(tx); print("deploy tx",tx)
receipt=client.wait_for_finalization(tx)
print(json.dumps(receipt,default=str)[:1500])
json.dump({"deployer":account.address,"tx_hash":tx,"receipt":json.loads(json.dumps(receipt,default=str))},open(os.path.join(base,"deploy_result.json"),"w"),indent=2,default=str)
