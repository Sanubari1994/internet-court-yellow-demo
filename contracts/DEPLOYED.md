# YellowRoomCourt — Deployment Record (Studio testnet, chain 61999)

- Contract: 0x1d72B2A04E01356ab9A5d956BCf375674EcAD0F4
- Deploy tx: 0x4f98ccf9c27dbdfce4b722c9ee192b3e7fde93f047010ed3d1d90f1b4be4eeef
- Deployer (agent wallet): 0x95D63947a0F8024ABc59b6D2c16c4bB776A2ca87
- Runner pin: py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0 (v0.4.0)
- Explorer: https://explorer-studio.genlayer.com/address/0x1d72B2A04E01356ab9A5d956BCf375674EcAD0F4

## E2E test (2026-12-11 ~22:15 WIB)
- dispute demo-001 filed (buyer agent wallet, seller disposable 0x1F9D13887ccAd43715D5a75c1E7459C2555cf75b)
- brief: 150-word earbuds product description (battery life + Bluetooth 5.3)
- delivery: "These earbuds suck, battery bad."
- judge_dispute ACCEPTED by consensus
- verdict: buyer_wins, split_buyer_pct 100
- reasoning: "The delivery failed to meet the brief's requirements of a 150-word product description mentioning battery life and Bluetooth 5.3, instead providing an unrelated short opinion."

## Notes
- Earlier deploys (superseded, buggy sender check):
  - 0xeD73A4104bc39a5A6EFBa3592Ed2B7B7D24f2639 (v1, str comparison bug)
  - 0x1f7Fb6E51E0231003e730875162c8a825db607e8 (v2, Address-in-str-field bug)
- Lesson: the genlayer CLI encodes 0x-address-shaped args as Address objects;
  buyer/seller must be typed Address in both the method signature and storage.
