# Yellow demo — Mission 101 Internet Court x Yellow (SANDBOX)

Dua agen (buyer + seller) berdagang di dalam satu Yellow settlement room
(app session) di **Nitrolite v1 sandbox**. Buyer deposit 10 yusd, dana
di-escrow di room (buyer 10 / seller 0), lalu `applyVerdictSplit()` — yang di
video demo dipakai setelah verdict GenLayer keluar — memindah alokasi ke
split verdict (default buyer 7 / seller 3) dan menutup session.

**Sandbox saja.** Wallet buyer/seller disposable, dibuat lokal, disimpan
hanya di `.env` (mode 600). Bukan mainnet, bukan dana asli, bukan wallet user.

## Install

```bash
cd yellow-demo   # from the repository root
npm install
```

## Jalankan

```bash
npm run demo        # alur lengkap: faucet → connect → home channel → session → deposit → operate → read → verdict split → close
npm run demo:setup  # fase 1 saja: sampai escrow 10/0, session tetap TERBUKA (untuk file dispute GenLayer)
npm run demo:settle -- --buyer-pct=P        # fase 2: verdict GenLayer (PERSEN) dikonversi ke jumlah aset + close
npm run demo:settle -- --buyer=N --seller=M  # fase 2 alternatif: jumlah aset yang sudah dikonversi
npm run check:verdict                        # checks konversi persen -> jumlah (tanpa network)
npm run faucet      # hanya faucet + cek saldo (client.getBalances)
npm run probe       # hanya connect + getConfig/getBlockchains/getAssets/getBalances
```

PENTING: folder ini adalah **helper Yellow berbasis environment** — ia
tidak pernah membaca GenLayer, dan `VERDICT_BUYER`/`VERDICT_SELLER` di
`.env` adalah **jumlah aset**, bukan persen. Command yang benar-benar
membaca verdict GenLayer adalah bridge `demo/run_demo.sh` di repo induk:
`demo:setup` → file dispute + judge di GenLayer → konversi
`split_buyer_pct` (persen) ke jumlah aset via `src/verdict.ts` (floor di
presisi aset, sisa ke seller, total selalu persis) → `demo:settle
--buyer-pct=P`.
Monitor otomatis (`yellow-monitor.sh`, probe tiap 15 mnt sampai 12 Des 23:59
UTC) menjalankan `npm run demo` begitu node kembali up.

Ulangi kapan saja dengan `npm run demo` — tiap run membuat app session baru
(`applicationId` diberi suffix waktu) dan menulis ulang `result.json`.

## Yang dibuktikan tiap langkah

| # | Langkah | Bukti di output / result.json |
|---|---------|-------------------------------|
| 1 | Faucet sandbox | `faucet.httpStatus` + body (POST `https://clearnet-sandbox.yellow.com/faucet/requestTokens`) |
| 2 | Connect ke Nitronode sandbox | `connect` ok + alamat buyer/seller |
| 3 | Inspect node | `node` (address/version), chain Sepolia `11155111`, asset `yusd` + decimals |
| 4 | Home channel buyer | `home-deposit` — 10 yusd masuk home channel (approve + deposit + checkpoint) |
| 5 | Buat app session | `appSessionId`, participants buyer+seller, weight 1+1, quorum 2 |
| 6 | Deposit 10 ke session | `stateAfterDeposit`: buyer 10 / seller 0 |
| 7 | Operate escrow | `stateAfterOperate`: buyer 10 / seller 0, version naik |
| 8 | Baca state | `stateReadBack` via `getAppSessions`: allocations + version |
| 9 | Verdict split + close | `stateAfterVerdict` (buyer 7 / seller 3), `stateAfterClose` (`isClosed: true`) |

## Catatan penting

- **Aset sandbox v1 adalah `yusd`**, bukan `ytest.USD`. `ytest.USD` adalah
  nama aset di Clearnet v0.5 (`wss://clearnet-sandbox.yellow.com/ws`).
  Di v1 (`wss://nitronode-sandbox.yellow.org/v1/ws`) asetnya `yusd` di
  Sepolia 11155111 (token `0x67a5f0b0553e22689a539b80cbe4a1cd126e2bde`,
  6 decimals). `.env` memakai `ASSET=yusd`; skrip gagal jelas kalau aset
  tidak ada di `client.getAssets()`.
- **Faucet endpoint lama sudah tidak aktif.** `POST
  https://clearnet-sandbox.yellow.com/faucet/requestTokens` mengembalikan
  HTTP 404 (nginx). Dok resmi v1 (`prerequisites.mdx`) menulis endpoint itu
  sebagai "coming soon: faucet endpoint pending" — faucet v1 adanya di dalam
  sandbox playground (`https://nitronode-sandbox.yellow.org/v1/playground/`,
  UI, bukan API). Skrip tetap mencoba endpoint itu dulu dan mencatat
  hasilnya di `result.json`, lalu lanjut (saldo dicek lewat
  `client.getBalances`).
- **Proxy VM.** VM ini hanya bisa keluar lewat egress proxy. WebSocket
  bawaan Node tidak memakai proxy itu, jadi `src/proxy-ws.ts` mengganti
  `globalThis.WebSocket` dengan client `ws` + `HttpsProxyAgent` (CA
  `/etc/ssl/certs/hatch-egress-ca.pem`). Tanpa ini, connect gagal bahkan
  saat node sehat. Di mesin sendiri (tanpa proxy) shim ini tidak merusak
  apa-apa: kalau `HTTPS_PROXY` tidak diset, `ws` dipakai langsung.
- Alur ini mengikuti contoh resmi `layer-3/docs`
  `examples/nitrolite-v1-lifecycle` (SDK `@yellow-org/sdk` v1,
  `packCreateAppSessionRequestV1`, `packAppStateUpdateV1`,
  `AppStateUpdateIntent`, `submitAppSessionDeposit` / `submitAppState`).
  Ditulis ulang untuk kasus ini (buyer/seller, escrow 10, verdict 7/3),
  bukan copy mentah.

## Status terakhir (2026-12-11 ~22:11 WIB)

**Sandbox node sedang DOWN — demo belum bisa jalan end-to-end.**
`wss://nitronode-sandbox.yellow.org/v1/ws` menjawab HTTP 503 pada WS
handshake (dicek berulang 15:00–15:11 UTC via curl, client `ws` lewat
proxy, dan fetch halaman playground — semuanya 503). Faucet juga 404
(lihat di atas). Yang sudah terbukti jalan: install SDK, pembuatan wallet
disposable, script demo lengkap (sampai tahap connect), dan koneksi proxy
WebSocket (tunnel TLS ke host Yellow berhasil; yang gagal adalah respons
503 dari server Yellow sendiri). Jalankan ulang `npm run demo` begitu
node kembali up — tidak ada yang perlu diubah di skrip.
