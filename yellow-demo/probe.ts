import 'dotenv/config';
import { Client, createSigners, withBlockchainRPC } from '@yellow-org/sdk';

const ws = process.env.NITRONODE_WS_URL!;
const rpc = process.env.RPC_URL!;
const chainId = BigInt(process.env.CHAIN_ID!);
const buyerPk = process.env.BUYER_PRIVATE_KEY as `0x${string}`;
const buyerAddr = process.env.BUYER_ADDRESS!;

const { stateSigner, txSigner } = createSigners(buyerPk);
const client = await Client.create(ws, stateSigner, txSigner, withBlockchainRPC(chainId, rpc));
try {
  console.log('connected as', client.getUserAddress());
  const cfg = await client.getConfig();
  console.log('node:', JSON.stringify(cfg, (k, v) => typeof v === 'bigint' ? v.toString() : v));
  const chains = await client.getBlockchains();
  console.log('chains:', JSON.stringify(chains, (k, v) => typeof v === 'bigint' ? v.toString() : v));
  for (const c of chains) {
    try {
      const assets = await client.getAssets(c.id);
      console.log(`assets chain ${c.id}:`, JSON.stringify(assets, (k, v) => typeof v === 'bigint' ? v.toString() : v));
    } catch (e) {
      console.log(`assets chain ${c.id} ERROR:`, e instanceof Error ? e.message : e);
    }
  }
  const bals = await client.getBalances(buyerAddr as `0x${string}`);
  console.log('balances:', JSON.stringify(bals, (k, v) => typeof v === 'bigint' ? v.toString() : v));
} finally {
  await client.close();
}
