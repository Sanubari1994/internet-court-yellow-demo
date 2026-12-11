// Standalone: request sandbox faucet tokens for the buyer, then show balances.
import './proxy-ws.js';
import 'dotenv/config';
import { Client, createSigners, withBlockchainRPC } from '@yellow-org/sdk';
import type { Address } from 'viem';

const FAUCET_URL = 'https://clearnet-sandbox.yellow.com/faucet/requestTokens';
const buyer = process.env.BUYER_ADDRESS as Address;

const res = await fetch(FAUCET_URL, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ userAddress: buyer }),
});
console.log('faucet HTTP', res.status);
console.log((await res.text()).slice(0, 500));

const { stateSigner, txSigner } = createSigners(process.env.BUYER_PRIVATE_KEY as `0x${string}`);
const client = await Client.create(
  process.env.NITRONODE_WS_URL!,
  stateSigner,
  txSigner,
  withBlockchainRPC(BigInt(process.env.CHAIN_ID!), process.env.RPC_URL!),
);
try {
  const bals = await client.getBalances(buyer);
  console.log('balances:', JSON.stringify(bals, (_k, v) => (typeof v === 'bigint' ? v.toString() : v)));
} finally {
  await client.close();
}
