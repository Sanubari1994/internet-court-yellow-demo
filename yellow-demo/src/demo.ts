// Yellow (Nitrolite v1) sandbox HELPER — Mission 101 Internet Court x Yellow.
//
// IMPORTANT, two different commands live in this repo:
// 1. THIS file (npm run demo / demo:setup / demo:settle) is the
//    environment-driven Yellow helper. It never reads GenLayer. In
//    full/setup mode the split comes from VERDICT_BUYER / VERDICT_SELLER
//    env vars, which are ASSET AMOUNTS (e.g. 7 and 3), not percentages.
// 2. demo/run_demo.sh is the end-to-end BRIDGE: it files/judges the
//    dispute on GenLayer, reads the verdict percentage, converts it to
//    asset amounts via src/verdict.ts, and only then calls this helper's
//    settle phase with those amounts.
//
// Buyer + seller trade inside one Yellow settlement room (app session).
// Buyer deposits 10 yusd; initial escrow allocation buyer 10 / seller 0;
// then the verdict split is applied and the session closes.
//
// SANDBOX ONLY. Disposable wallets from .env. Never mainnet, never real funds.
import './proxy-ws.js';
import { verdictToAmounts } from './verdict.js';
import 'dotenv/config';

import fs from 'node:fs';
import { Decimal } from 'decimal.js';
import { isAddress, type Address, type Hex } from 'viem';
import {
  AppSessionWalletSignerV1,
  AppStateUpdateIntent,
  Client,
  EthereumMsgSigner,
  createSigners,
  packAppStateUpdateV1,
  packCreateAppSessionRequestV1,
  withBlockchainRPC,
  type AppDefinitionV1,
  type AppSessionInfoV1,
  type AppStateUpdateV1,
} from '@yellow-org/sdk';

// ---------------------------------------------------------------- config
function requireEnv(name: string): string {
  const v = process.env[name]?.trim();
  if (!v) throw new Error(`Missing required environment variable: ${name}`);
  return v;
}
function privateKeyEnv(name: string): Hex {
  const v = requireEnv(name);
  if (!/^0x[0-9a-fA-F]{64}$/.test(v)) throw new Error(`${name} must be a 0x-prefixed 32-byte hex key`);
  return v as Hex;
}

const BUYER_PK = privateKeyEnv('BUYER_PRIVATE_KEY');
const SELLER_PK = privateKeyEnv('SELLER_PRIVATE_KEY');
const WS_URL = requireEnv('NITRONODE_WS_URL');
const RPC_URL = requireEnv('RPC_URL');
const CHAIN_ID = BigInt(requireEnv('CHAIN_ID'));
const ASSET = requireEnv('ASSET').toLowerCase();
const AMOUNT = new Decimal(requireEnv('APP_SESSION_AMOUNT')); // 10
const ASSET_DECIMALS = Number(process.env.ASSET_DECIMALS?.trim() || '6'); // yusd: 6
// Env-driven helper split, in ASSET AMOUNTS (not percentages). Only used
// by the full phase; the GenLayer bridge passes its own converted amounts.
const VERDICT_BUYER = new Decimal(process.env.VERDICT_BUYER?.trim() || '7');
const VERDICT_SELLER = new Decimal(process.env.VERDICT_SELLER?.trim() || '3');
const APPLICATION_ID = requireEnv('APPLICATION_ID');
const FAUCET_URL = 'https://clearnet-sandbox.yellow.com/faucet/requestTokens';

// ---------------------------------------------------------------- phases
// full (default): faucet -> connect -> session -> deposit -> escrow -> verdict split -> close.
//   Verdict split comes from VERDICT_BUYER / VERDICT_SELLER env vars.
// setup: same as full but stops after stage 8 (escrow, read-back). The
//   session stays open so a real GenLayer dispute can be filed against it.
// settle --buyer-pct=P: reconnects, loads appSessionId from result.json,
//   converts the GenLayer verdict percentage P of the room total into
//   asset amounts (src/verdict.ts: floor at asset precision, remainder to
//   seller, total preserved exactly), applies it + closes.
// settle --buyer N --seller M: same, with pre-converted AMOUNTS.
//   demo/run_demo.sh (the bridge) uses --buyer-pct with the real verdict.
const argv = process.argv.slice(2);
const PHASE = (argv.find((a) => a.startsWith('--phase='))?.split('=')[1] ?? 'full') as 'full' | 'setup' | 'settle';
const argNum = (name: string) => {
  const v = argv.find((a) => a.startsWith(`--${name}=`))?.split('=')[1];
  return v === undefined ? undefined : new Decimal(v);
};
let VERDICT_BUYER_RUN = VERDICT_BUYER;
let VERDICT_SELLER_RUN = VERDICT_SELLER;
if (PHASE === 'settle') {
  const pct = argNum('buyer-pct');
  if (pct !== undefined) {
    // Percentage in, amounts out — never pass a percentage as an amount.
    const amounts = verdictToAmounts(pct.toNumber(), AMOUNT, ASSET_DECIMALS);
    VERDICT_BUYER_RUN = amounts.buyer;
    VERDICT_SELLER_RUN = amounts.seller;
    console.log(`verdict ${pct}% of ${AMOUNT} ${ASSET} -> buyer ${amounts.buyer} / seller ${amounts.seller} ${ASSET}`);
  } else {
    const b = argNum('buyer');
    const s = argNum('seller');
    if (b === undefined || s === undefined) throw new Error('settle needs --buyer-pct=P (GenLayer verdict) or --buyer=N --seller=M (amounts)');
    if (!b.plus(s).equals(AMOUNT)) throw new Error(`settle split ${b}+${s} must equal ${AMOUNT} (amounts, not percentages)`);
    VERDICT_BUYER_RUN = b;
    VERDICT_SELLER_RUN = s;
  }
}
if (PHASE !== 'full' && PHASE !== 'setup' && PHASE !== 'settle') throw new Error(`unknown --phase=${PHASE}`);

if (BUYER_PK.toLowerCase() === SELLER_PK.toLowerCase()) throw new Error('Buyer and seller keys must differ');
if (PHASE === 'full' && !VERDICT_BUYER.plus(VERDICT_SELLER).equals(AMOUNT)) {
  throw new Error(`Env verdict amounts ${VERDICT_BUYER}+${VERDICT_SELLER} must equal ${AMOUNT} (amounts, not percentages)`);
}

// ---------------------------------------------------------------- result log
type Step = { step: string; status: 'ok' | 'failed' | 'skipped'; detail: string; error?: string };
const steps: Step[] = [];
const result: Record<string, unknown> = {
  demo: 'genlayer-mission-101 yellow settlement room (sandbox)',
  generatedAt: new Date().toISOString(),
  sandbox: true,
  mainnet: false,
  buyerAddress: '',
  sellerAddress: '',
  chainId: CHAIN_ID.toString(),
  asset: ASSET,
  applicationId: APPLICATION_ID,
  sessionAmount: AMOUNT.toFixed(),
  verdictSplit: { buyer: VERDICT_BUYER_RUN.toFixed(), seller: VERDICT_SELLER_RUN.toFixed() },
  rerunCommand: 'npm run demo',
  steps,
};
function ok(step: string, detail: string) {
  steps.push({ step, status: 'ok', detail });
  console.log(`  [ok] ${step}: ${detail}`);
}
function fail(step: string, detail: string, error: unknown) {
  const msg = error instanceof Error ? error.message : String(error);
  steps.push({ step, status: 'failed', detail, error: msg });
  console.log(`  [FAIL] ${step}: ${detail} :: ${msg}`);
}
function stage(title: string) {
  console.log(`\n== ${title} ==`);
}
function writeResult(extra: Record<string, unknown> = {}) {
  Object.assign(result, extra);
  fs.writeFileSync(new URL('../result.json', import.meta.url), JSON.stringify(result, null, 2) + '\n');
}

// ---------------------------------------------------------------- faucet
async function requestFaucet(address: Address) {
  stage('1. Sandbox faucet (ytest.USD / yusd test tokens)');
  try {
    const res = await fetch(FAUCET_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ userAddress: address }),
    });
    const body = (await res.text()).slice(0, 500);
    result.faucet = { url: FAUCET_URL, httpStatus: res.status, body };
    if (res.ok) ok('faucet', `HTTP ${res.status} — ${body}`);
    else fail('faucet', `HTTP ${res.status} — ${body}`, new Error(`faucet HTTP ${res.status}`));
  } catch (e) {
    result.faucet = { url: FAUCET_URL, httpStatus: null, body: null };
    fail('faucet', 'request threw', e);
  }
}

// ---------------------------------------------------------------- clients
type Clients = { buyer: Client; seller: Client };
function enableNodeLocalAccountTransactions(client: Client) {
  const c = client as unknown as {
    createEVMClients?: (chainId: bigint, rpcURL: string) => {
      walletClient?: { account?: unknown; writeContract?: (r: Record<string, unknown>) => Promise<Hex> } | null;
    };
  };
  const orig = c.createEVMClients?.bind(client);
  if (!orig) return;
  c.createEVMClients = (chainId, rpcURL) => {
    const r = orig(chainId, rpcURL);
    const wc = r.walletClient;
    if (!wc?.account || !wc.writeContract) return r;
    const localAccount = wc.account;
    const origWrite = wc.writeContract.bind(wc);
    wc.writeContract = (req: Record<string, unknown>) => origWrite({ ...req, account: localAccount });
    return r;
  };
}

async function connectClients(): Promise<Clients | null> {
  stage('2. Connect to sandbox Nitronode');
  for (let attempt = 1; attempt <= 3; attempt++) {
    try {
      const b = createSigners(BUYER_PK);
      const s = createSigners(SELLER_PK);
      const buyer = await Client.create(WS_URL, b.stateSigner, b.txSigner, withBlockchainRPC(CHAIN_ID, RPC_URL));
      const seller = await Client.create(WS_URL, s.stateSigner, s.txSigner, withBlockchainRPC(CHAIN_ID, RPC_URL));
      enableNodeLocalAccountTransactions(buyer);
      enableNodeLocalAccountTransactions(seller);
      result.buyerAddress = buyer.getUserAddress();
      result.sellerAddress = seller.getUserAddress();
      ok('connect', `buyer=${buyer.getUserAddress()} seller=${seller.getUserAddress()} (attempt ${attempt})`);
      return { buyer, seller };
    } catch (e) {
      fail('connect', `attempt ${attempt}/3`, e);
      if (attempt < 3) await new Promise((r) => setTimeout(r, 10_000));
    }
  }
  return null;
}

// ---------------------------------------------------------------- helpers
async function inspectNode(client: Client) {
  stage('3. Inspect node config / chains / assets');
  const cfg = await client.getConfig();
  result.node = { address: cfg.nodeAddress, version: cfg.nodeVersion };
  ok('node-config', `node=${cfg.nodeAddress} version=${cfg.nodeVersion}`);
  const chains = await client.getBlockchains();
  const chain = chains.find((c) => c.id === CHAIN_ID);
  if (!chain) throw new Error(`chain ${CHAIN_ID} not listed by node`);
  ok('node-chain', `chain=${chain.name} id=${chain.id.toString()}`);
  const assets = await client.getAssets(CHAIN_ID);
  const asset = assets.find((a) => a.symbol.toLowerCase() === ASSET);
  result.nodeAssets = assets.map((a) => ({ symbol: a.symbol, decimals: a.decimals }));
  if (!asset) throw new Error(`asset ${ASSET} not listed on chain ${CHAIN_ID}; node lists: ${assets.map((a) => a.symbol).join(', ')}`);
  ok('node-asset', `asset=${asset.symbol} decimals=${asset.decimals}`);
}

async function logBalances(client: Client, label: string) {
  const out: Record<string, string> = {};
  for (const [name, addr] of [['buyer', result.buyerAddress as string], ['seller', result.sellerAddress as string]] as const) {
    const bals = await client.getBalances(addr as Address);
    out[name] = JSON.stringify(bals, (_k, v) => (typeof v === 'bigint' ? v.toString() : v));
  }
  result[label] = out;
  ok(label, JSON.stringify(out));
}

function allocationFor(session: AppSessionInfoV1, participant: Address, asset: string): Decimal {
  const a = session.allocations.find(
    (e) => e.participant.toLowerCase() === participant.toLowerCase() && e.asset.toLowerCase() === asset,
  );
  return a?.amount ?? new Decimal(0);
}
function logSession(label: string, session: AppSessionInfoV1, buyer: Address, seller: Address) {
  const line = `version=${session.version.toString()} closed=${session.isClosed} buyer=${allocationFor(session, buyer, ASSET).toFixed()} seller=${allocationFor(session, seller, ASSET).toFixed()} ${ASSET}`;
  console.log(`  ${label}: ${line}`);
  return {
    version: session.version.toString(),
    isClosed: session.isClosed,
    buyer: allocationFor(session, buyer, ASSET).toFixed(),
    seller: allocationFor(session, seller, ASSET).toFixed(),
  };
}
async function getSession(client: Client, id: string): Promise<AppSessionInfoV1> {
  const { sessions } = await client.getAppSessions({ appSessionId: id });
  const s = sessions[0];
  if (!s) throw new Error(`app session ${id} not returned by node`);
  return s;
}
function sessionSigner(pk: Hex) {
  return new AppSessionWalletSignerV1(new EthereumMsgSigner(pk));
}
async function signUpdate(update: AppStateUpdateV1, buyerSig: AppSessionWalletSignerV1, sellerSig: AppSessionWalletSignerV1) {
  const payload = packAppStateUpdateV1(update);
  return [await buyerSig.signMessage(payload), await sellerSig.signMessage(payload)] as [Hex, Hex];
}

// ---------------------------------------------------------------- main flow
async function main() {
  const buyerAddr = (await import('viem/accounts')).privateKeyToAccount(BUYER_PK).address as Address;
  const sellerAddr = (await import('viem/accounts')).privateKeyToAccount(SELLER_PK).address as Address;
  result.buyerAddress = buyerAddr;
  result.sellerAddress = sellerAddr;
  console.log(`buyer=${buyerAddr}\nseller=${sellerAddr}\namount=${AMOUNT.toFixed()} ${ASSET}  verdict=${VERDICT_BUYER.toFixed()}/${VERDICT_SELLER.toFixed()}`);

  await requestFaucet(buyerAddr);

  const clients = await connectClients();
  if (!clients) {
    writeResult({ completed: false, failedAt: 'connect' });
    console.log('\nDEMO STOPPED: could not connect to sandbox Nitronode (see result.json).');
    process.exitCode = 1;
    return;
  }
  const { buyer, seller } = clients;
  // signers are needed in every phase (setup/full create them below too;
  // settle reuses them to co-sign the verdict split + close)
  const buyerSessionSigner = sessionSigner(BUYER_PK);
  const sellerSessionSigner = sessionSigner(SELLER_PK);
  let session: AppSessionInfoV1 | null = null;
  let appSessionId = '';
  try {
    if (PHASE === 'settle') {
      stage('0. Resume session from result.json');
      const prev = JSON.parse(fs.readFileSync(new URL('../result.json', import.meta.url), 'utf8')) as Record<string, unknown>;
      // keep the setup-phase evidence; only the verdict split + new steps change
      Object.assign(result, prev);
      result.verdictSplit = { buyer: VERDICT_BUYER_RUN.toFixed(), seller: VERDICT_SELLER_RUN.toFixed() };
      result.generatedAt = new Date().toISOString();
      steps.push(...(prev.steps as Step[]));
      result.steps = steps;
      appSessionId = prev.appSessionId as string;
      if (!appSessionId) throw new Error('result.json has no appSessionId — run --phase=setup first');
      session = await getSession(buyer, appSessionId);
      result.appSessionId = appSessionId;
      result.stateResumed = logSession('resumed', session, buyerAddr, sellerAddr);
      ok('resume-session', `appSessionId=${appSessionId} version=${session.version.toString()} closed=${session.isClosed}`);
      if (session.isClosed) throw new Error('session already closed — nothing to settle');
    } else {
    await inspectNode(buyer);
    await logBalances(buyer, 'balancesBefore');

    stage('4. Home channel (buyer funds the room)');
    for (const [c, name] of [[buyer, 'buyer'], [seller, 'seller']] as const) {
      try {
        await c.setHomeBlockchain(ASSET, CHAIN_ID);
        ok(`home-blockchain-${name}`, `${name} home chain set to ${CHAIN_ID}`);
      } catch (e) {
        if (String(e instanceof Error ? e.message : e).includes('already set')) ok(`home-blockchain-${name}`, 'already set');
        else throw e;
      }
    }
    // Deposit AMOUNT into the buyer's home channel from on-chain funds.
    const signed = await buyer.getLatestState(buyerAddr, ASSET, true).catch(() => null);
    const have = signed?.homeLedger.userBalance ?? new Decimal(0);
    console.log(`  home-channel signed balance before: ${have.toFixed()} ${ASSET}`);
    if (have.lessThan(AMOUNT)) {
      const onChain = await buyer.getOnChainBalance(CHAIN_ID, ASSET, buyerAddr);
      console.log(`  on-chain ${ASSET} balance: ${onChain.toFixed()}`);
      if (onChain.lessThan(AMOUNT)) {
        throw new Error(`buyer needs ${AMOUNT.toFixed()} ${ASSET} on-chain (has ${onChain.toFixed()}); faucet did not fund this wallet`);
      }
      const deficit = AMOUNT.minus(have);
      await buyer.approveToken(CHAIN_ID, ASSET, deficit);
      ok('approve', `approved ${deficit.toFixed()} ${ASSET}`);
      const dep = await buyer.deposit(CHAIN_ID, ASSET, deficit);
      console.log(`  deposit state: version=${dep.version.toString()} homeBalance=${dep.homeLedger.userBalance.toFixed()}`);
      const tx = await buyer.checkpoint(ASSET).catch(() => null);
      ok('home-deposit', `deposited ${deficit.toFixed()} ${ASSET}${tx ? ` checkpoint tx=${tx}` : ' (no on-chain checkpoint needed)'}`);
    } else {
      ok('home-deposit', `already funded: ${have.toFixed()} ${ASSET} in home channel`);
    }

    stage('5. Create app session (settlement room)');
    if (!isAddress(buyerAddr) || !isAddress(sellerAddr)) throw new Error('invalid participant address');
    const appId = `${APPLICATION_ID}-${Date.now().toString(36)}`;
    result.applicationIdUsed = appId;
    try {
      await (seller as unknown as { registerApp: (id: string, meta: string, pub: boolean) => Promise<unknown> }).registerApp(appId, JSON.stringify({ name: 'Internet Court x Yellow demo' }), true);
      ok('register-app', `app=${appId}`);
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      if (msg.includes('apps.v1 group is disabled')) ok('register-app', 'app registry disabled on this node; continuing');
      else throw e;
    }
    const definition: AppDefinitionV1 = {
      applicationId: appId,
      participants: [
        { walletAddress: buyerAddr, signatureWeight: 1 },
        { walletAddress: sellerAddr, signatureWeight: 1 },
      ],
      quorum: 2,
      nonce: BigInt(Date.now()) * 1_000_000n + BigInt(Math.floor(Math.random() * 1_000_000)),
    };
    const sessionData = JSON.stringify({ intent: 'init', useCase: 'internet-court-demo', trade: 'buyer-vs-seller' });
    const createPayload = packCreateAppSessionRequestV1(definition, sessionData);
    const createSigs = [
      await buyerSessionSigner.signMessage(createPayload),
      await sellerSessionSigner.signMessage(createPayload),
    ] as [Hex, Hex];
    const created = await buyer.createAppSession(definition, sessionData, createSigs);
    appSessionId = created.appSessionId;
    result.appSessionId = appSessionId;
    ok('create-session', `appSessionId=${appSessionId} version=${created.version} status=${created.status}`);

    session = await getSession(buyer, appSessionId);
    result.stateAfterCreate = logSession('after create', session, buyerAddr, sellerAddr);

    stage('6. Deposit 10 into the session (escrow)');
    const depositUpdate: AppStateUpdateV1 = {
      appSessionId,
      intent: AppStateUpdateIntent.Deposit,
      version: session.version + 1n,
      allocations: [
        { participant: buyerAddr, asset: ASSET, amount: AMOUNT },
        { participant: sellerAddr, asset: ASSET, amount: new Decimal(0) },
      ],
      sessionData: JSON.stringify({ intent: 'buyer_deposit', amount: AMOUNT.toFixed() }),
    };
    const depositSigs = await signUpdate(depositUpdate, buyerSessionSigner, sellerSessionSigner);
    await buyer.submitAppSessionDeposit(depositUpdate, depositSigs, ASSET, AMOUNT);
    session = await getSession(buyer, appSessionId);
    result.stateAfterDeposit = logSession('after deposit', session, buyerAddr, sellerAddr);
    ok('session-deposit', `buyer=${AMOUNT.toFixed()} seller=0 ${ASSET}`);

    stage('7. Operate: initial escrow allocation (buyer 10 / seller 0)');
    const operateUpdate: AppStateUpdateV1 = {
      appSessionId,
      intent: AppStateUpdateIntent.Operate,
      version: session.version + 1n,
      allocations: [
        { participant: buyerAddr, asset: ASSET, amount: AMOUNT },
        { participant: sellerAddr, asset: ASSET, amount: new Decimal(0) },
      ],
      sessionData: JSON.stringify({ intent: 'escrow', note: 'deliverable sent, dispute opened' }),
    };
    await buyer.submitAppState(operateUpdate, await signUpdate(operateUpdate, buyerSessionSigner, sellerSessionSigner));
    session = await getSession(buyer, appSessionId);
    result.stateAfterOperate = logSession('after operate (escrow)', session, buyerAddr, sellerAddr);
    ok('operate-escrow', `buyer=${AMOUNT.toFixed()} seller=0 ${ASSET}`);

    stage('8. Read session state (proof)');
    session = await getSession(buyer, appSessionId);
    result.stateReadBack = logSession('read-back', session, buyerAddr, sellerAddr);
    ok('read-state', `version=${session.version.toString()} allocations buyer=${allocationFor(session, buyerAddr, ASSET).toFixed()} seller=${allocationFor(session, sellerAddr, ASSET).toFixed()}`);
    } // end else (setup/full stages 3-8)

    if (PHASE === 'setup') {
      writeResult({ completed: false, failedAt: null, phase: 'setup' });
      console.log('\nSETUP COMPLETE. Session is open with escrow 10/0 — file the GenLayer dispute, then run --phase=settle with the real verdict split.');
      return;
    }
    if (!session || !appSessionId) throw new Error('no session to settle — run --phase=setup first');

    stage('9. Apply GenLayer verdict split + close');
    const verdictUpdate: AppStateUpdateV1 = {
      appSessionId,
      intent: AppStateUpdateIntent.Operate,
      version: session.version + 1n,
      allocations: [
        { participant: buyerAddr, asset: ASSET, amount: VERDICT_BUYER_RUN },
        { participant: sellerAddr, asset: ASSET, amount: VERDICT_SELLER_RUN },
      ],
      sessionData: JSON.stringify({ intent: 'verdict_split', buyer: VERDICT_BUYER_RUN.toFixed(), seller: VERDICT_SELLER_RUN.toFixed() }),
    };
    await buyer.submitAppState(verdictUpdate, await signUpdate(verdictUpdate, buyerSessionSigner, sellerSessionSigner));
    session = await getSession(buyer, appSessionId);
    result.stateAfterVerdict = logSession('after verdict split', session, buyerAddr, sellerAddr);
    ok('verdict-split', `buyer=${VERDICT_BUYER_RUN.toFixed()} seller=${VERDICT_SELLER_RUN.toFixed()} ${ASSET}`);

    const closeUpdate: AppStateUpdateV1 = {
      appSessionId,
      intent: AppStateUpdateIntent.Close,
      version: session.version + 1n,
      allocations: [
        { participant: buyerAddr, asset: ASSET, amount: VERDICT_BUYER_RUN },
        { participant: sellerAddr, asset: ASSET, amount: VERDICT_SELLER_RUN },
      ],
      sessionData: JSON.stringify({ intent: 'close', verdict: 'genlayer' }),
    };
    await buyer.submitAppState(closeUpdate, await signUpdate(closeUpdate, buyerSessionSigner, sellerSessionSigner));
    session = await getSession(buyer, appSessionId);
    result.stateAfterClose = logSession('after close', session, buyerAddr, sellerAddr);
    ok('close-session', `closed=${session.isClosed}`);

    await logBalances(buyer, 'balancesAfter');
    writeResult({ completed: true, failedAt: null });
    console.log('\nDEMO COMPLETE. Session closed with verdict split.');
  } catch (e) {
    fail('demo', 'aborted', e);
    writeResult({ completed: false, failedAt: steps[steps.length - 1]?.step ?? 'unknown' });
    console.log('\nDEMO STOPPED EARLY — see result.json for the exact failing step.');
    process.exitCode = 1;
  } finally {
    await Promise.allSettled([buyer.close(), seller.close()]);
  }
}

main().catch((e) => {
  console.error('Fatal:', e instanceof Error ? e.message : e);
  writeResult({ completed: false, failedAt: 'fatal' });
  process.exit(1);
});
