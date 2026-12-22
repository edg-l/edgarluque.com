+++
title = "How Block Access Lists are implemented in ethrex"
description = "How the ethrex Ethereum client records an EIP-7928 Block Access List while building a block and uses one to validate."
date = 2026-05-23
[taxonomies]
categories = ["rust", "evm", "performance"]
+++

A Block Access List (BAL) is a list of all the accounts and storage slots a block touches, with the values they end up having after each transaction, defined in [EIP-7928](https://eips.ethereum.org/EIPS/eip-7928).

Without it, a client can't know what a transaction will touch until it runs it, which makes it hard to load state ahead of time or to run transactions in parallel.

[ethrex](https://github.com/lambdaclass/ethrex) is an Ethereum execution client written in Rust, the part of a node that runs the transactions and keeps the state. It has to do two things with BALs: record one when it builds a block, and use the one it receives when it validates a block.

All the code here is from ethrex at commit [`c0995b947`](https://github.com/lambdaclass/ethrex/tree/c0995b947) (May 2026, around bal-devnet-7, one of the test networks for this EIP), it's changing quickly and `main` will look different.

## The data structures

The types are in [`block_access_list.rs`](https://github.com/lambdaclass/ethrex/blob/c0995b947/crates/common/types/block_access_list.rs), the list itself is a vector with one entry per address:

```rust
pub struct BlockAccessList {
    inner: Vec<AccountChanges>,
}

pub struct AccountChanges {
    pub address: Address,
    pub storage_changes: Vec<SlotChange>,
    // Slots that were read but not written.
    pub storage_reads: Vec<U256>,
    pub balance_changes: Vec<BalanceChange>,
    pub nonce_changes: Vec<NonceChange>,
    pub code_changes: Vec<CodeChange>,
}
```

An account has a balance, a nonce (a counter of transactions sent), and if it's a contract, also code and storage, which is a map from 256 bit slots to 256 bit values.

An address that was accessed without changing anything is still in the list, with all the vectors empty.

Each change is an index plus the value after the change:

```rust
pub struct SlotChange {
    pub slot: U256,
    pub slot_changes: Vec<StorageChange>,
}

pub struct StorageChange {
    pub block_access_index: u32,
    pub post_value: U256,
}

// BalanceChange, NonceChange and CodeChange have the same shape as StorageChange.
// ...
```

The whole list is encoded with [RLP](https://ethereum.org/en/developers/docs/data-structures-and-encoding/rlp/), the serialization format Ethereum uses, and its keccak256 hash goes in the block header as `block_access_list_hash`.

The EIP fixes the order (accounts by address, slots by key and changes by index), otherwise two clients could get different hashes for the same block.

## Block access index

The index says at which point of the block the change happened:

{{ bal_index_timeline() }}

Index 0 is for the system contracts called before any transaction, which store the parent [beacon block root](https://eips.ethereum.org/EIPS/eip-4788) and the parent [block hash](https://eips.ethereum.org/EIPS/eip-2935).

Transactions start at 1, and `n + 1` is for what runs after them: withdrawals, and the system calls that collect the [withdrawal](https://eips.ethereum.org/EIPS/eip-7002) and [consolidation](https://eips.ethereum.org/EIPS/eip-7251) requests.

## The recorder

When building a block, the EVM (the virtual machine that runs the contracts) reports what it touches to a `BlockAccessListRecorder`:

```rust
pub struct BlockAccessListRecorder {
    current_index: u32,
    touched_addresses: IndexSet<Address>,
    storage_reads: IndexMap<Address, IndexSet<U256>>,
    // slot -> list of (index, post_value)
    storage_writes: BTreeMap<Address, BTreeMap<U256, Vec<(u32, U256)>>>,
    // Values before the current transaction, to find writes that changed nothing.
    tx_initial_storage: BTreeMap<(Address, U256), U256>,
    tx_initial_code: BTreeMap<Address, Bytes>,
    balance_changes: BTreeMap<Address, Vec<(u32, U256)>>,
    nonce_changes: BTreeMap<Address, Vec<(u32, u64)>>,
    code_changes: BTreeMap<Address, Vec<(u32, Bytes)>>,
    // Slots that were read first and written later.
    reads_promoted_to_writes: BTreeMap<Address, Vec<U256>>,
    in_system_call: bool,
    // ...
}
```

We call `set_block_access_index` before each phase, and then methods like `record_storage_read` or `record_balance_change` add entries with the current index.

A write always pushes a new entry, even if the same transaction already wrote that slot. The duplicates are removed at the end in `build()`, which keeps the last value per index and sorts everything.

The `in_system_call` flag is there because system calls are made from a special [`SYSTEM_ADDRESS`](https://eips.ethereum.org/EIPS/eip-4788), which the EIP says must not be in the list just for being the caller.

## Reverts

A contract call can revert, which undoes all its state changes, but the EIP still wants to know what it accessed:

> State changes from the reverted call are discarded, but all accessed addresses MUST be included.

This means a slot written inside a reverted call has to end up as a read.

The recorder takes a checkpoint before entering a call, which only saves the length of each vector:

```rust
pub struct BlockAccessListCheckpoint {
    reads_promoted_len: BTreeMap<Address, usize>,
    storage_writes_len: BTreeMap<Address, BTreeMap<U256, usize>>,
    balance_changes_len: BTreeMap<Address, usize>,
    nonce_changes_len: BTreeMap<Address, usize>,
    code_changes_len: BTreeMap<Address, usize>,
}
```

If the call reverts, `restore` truncates the vectors to those lengths. Slots that the call wrote for the first time in the block are added to `storage_reads`.

This is why writes always push, if they updated the last entry in place the old value would be lost and truncating wouldn't bring it back.

There is nothing about `touched_addresses` or `storage_reads` in the checkpoint, because those have to survive the revert.

It copies no values, but it's not free either, it walks all the changes recorded so far in the block to get their lengths.

### Rejected transactions

There is another case where nothing should survive. When building a block, ethrex tries transactions from the [mempool](https://ethereum.org/en/developers/docs/transactions/) (the ones waiting to be included). If one turns out to be invalid it's left out of the block, without leaving any trace in the BAL.

For this there is a second checkpoint, which also saves the lengths of the touched addresses and the reads:

```rust
pub struct TxCheckpoint {
    inner: BlockAccessListCheckpoint,
    current_index: u32,
    touched_addresses_len: usize,
    storage_reads_lens: IndexMap<Address, usize>,
    initial_balances_len: usize,
    addresses_with_initial_code_len: usize,
}
```

Those fields use `IndexSet` and `IndexMap` from the [`indexmap`](https://docs.rs/indexmap/latest/indexmap/) crate, which keep insertion order and can be truncated like a `Vec`.

It's used in `apply_tx_to_payload`, in [`payload.rs`](https://github.com/lambdaclass/ethrex/blob/c0995b947/crates/blockchain/payload.rs).

## Net-zero filtering

If a transaction writes 5 to a slot that had 0, and later writes 0 again, nothing changed, and the EIP counts that slot as a read.

We can't know this at the time of the write, only when the transaction ends, that's why the first write of each slot saves the previous value in `tx_initial_storage`.

When the index moves to the next transaction, `filter_net_zero_storage` compares it with the last value written:

```rust
for ((addr, slot), pre_value) in &self.tx_initial_storage {
    if let Some(slots) = self.storage_writes.get(addr)
        && let Some(changes) = slots.get(slot)
    {
        let final_value = changes
            .iter()
            .filter(|(idx, _)| *idx == current_idx)
            .next_back()
            .map(|(_, val)| *val);

        if let Some(final_val) = final_value
            && final_val == *pre_value
        {
            slots_to_convert.push((*addr, *slot));
        }
    }
}
// ...
```

Then it removes the entries with the current index for those slots and adds the slots to `storage_reads`.

If an earlier transaction in the block did change the slot, that change stays, and `build()` skips the read because a slot can't be in both lists.

Code has its own version, `filter_net_zero_code`, and balances are compared in `build()`.

## Validating a block

A node gets new blocks from its consensus client (the other half of an Ethereum node) through the [Engine API](https://github.com/ethereum/execution-apis/tree/main/src/engine), and with `engine_newPayloadV5` the BAL comes next to the block.

ethrex then starts three threads inside a [`std::thread::scope`](https://doc.rust-lang.org/std/thread/fn.scope.html), in [`execute_block_pipeline`](https://github.com/lambdaclass/ethrex/blob/c0995b947/crates/blockchain/blockchain.rs):

{{ bal_parallel_scope() }}

If there is no BAL, like when syncing blocks from other nodes, the transactions run one by one with the recorder on, and the hash of the resulting BAL is compared with the one in the header.

### Prewarming

The warmer thread loads state into a cache shared with the EVM, which then finds it in memory instead of waiting for the disk.

Without a BAL it has to guess, `warm_block` runs the transactions ahead of time only to see what they load, in parallel but grouped by sender (an idea taken from [Nethermind](https://github.com/NethermindEth/nethermind), another client).

With a BAL there is nothing to guess, `warm_block_from_bal` loads all the accounts in the list, then the storage slots, then the code:

```rust
let account_addresses: Vec<Address> = accounts.iter().map(|ac| ac.address).collect();
store
    .prefetch_accounts(&account_addresses)
    .map_err(|e| EvmError::Custom(format!("prefetch_accounts: {e}")))?;
// ...
```

The EVM doesn't wait for the warmer, if it fails or falls behind, the EVM loads what it needs from disk.

### Parallel execution

A transaction may depend on what the previous ones wrote, but those values are already in the BAL, it doesn't need to wait for them.

Each transaction gets its own database, filled with the BAL changes from before it, then they all run in parallel with [`rayon`](https://docs.rs/rayon/latest/rayon/). This is in `execute_block_parallel`, in [`levm/mod.rs`](https://github.com/lambdaclass/ethrex/blob/c0995b947/crates/vm/backends/levm/mod.rs):

```rust
(0..n_txs)
    .into_par_iter()
    .map(|tx_idx| -> Result<_, EvmError> {
        // ...

        // tx_idx starts at 0 and the BAL index of this tx is tx_idx + 1,
        // so this applies all the changes before it.
        Self::seed_db_from_bal(
            &mut tx_db,
            bal,
            u32::try_from(tx_idx).unwrap_or(u32::MAX),
            &validation_index.accounts_by_min_index,
        )?;

        // ...
        tx_db.enable_bal_recording();
        // ...
    })
```

For example, if transaction 1 writes a slot and transaction 3 reads it, transaction 3 takes the value from the BAL.

The BAL could be lying about that value, but transaction 1 is also executed, and the block is rejected if its result doesn't match the BAL.

Here `seed_db_from_bal` copies all the earlier changes into each database, even the ones the transaction never looks at. This is what `LazyBalCursor` fixes in [#6669](https://github.com/lambdaclass/ethrex/pull/6669), merged a day after this commit, it looks up an account or slot in the BAL when the EVM first reads it.

### Merkleization

The block header has a `state_root`, the root hash of a [Merkle Patricia trie](https://ethereum.org/en/developers/docs/data-structures-and-encoding/patricia-merkle-trie/) with all the accounts, where each account also has the root of another trie with its storage.

Merkleization is applying the changes of the block to those tries and computing the new root.

The BAL has the final values, `bal_to_account_updates` takes the last change of each field, which are all sent to the merkleizer thread before running any transaction.

With all the changes in a single batch, `handle_merkleization_bal` can split the accounts between 16 threads to compute the storage roots, and then the state trie between another 16.

But at this commit it still waits for the EVM, because it reads from the channel until it's closed, which happens when execution returns.

[#6655](https://github.com/lambdaclass/ethrex/pull/6655) removes that wait, `synthesize_bal_updates` prepares the changes before the threads start, letting the merkleizer work at the same time as the EVM.

### Rejecting a bad BAL

On this path no new BAL is built to compare hashes, ethrex has to check the one it got in other ways.

Before running anything:

- The hash of the BAL bytes goes into the header, if they were modified the block hash won't match.
- `validate_ordering` checks that accounts, slots and indices are in order, without duplicates.
- `validate_header_bal_indices` checks that no index is bigger than `n + 1`.

After the transactions run, `validate_tx_execution` compares each one with the BAL in both directions: the changes in the BAL have to match the result, and the result can't have changes the BAL doesn't mention. The same is done for index `n + 1`.

Reads need something else, since `storage_reads` has no index and a read leaves no change to compare.

To find missing ones, each transaction has its own recorder (the `enable_bal_recording` call above), and everything it recorded must be in the BAL.

To find extra ones, there are two sets, `unread_storage_reads` with all the `storage_reads`, and `unaccessed_pure_accounts` with the accounts that have no changes and no reads. Entries are removed when something accesses them, and if any is left at the end the block is invalid. This is the "access check" in the diagram.

There is also a size limit from the EIP, the number of addresses plus storage keys can't be more than `block_gas_limit / 2000`, which is 30,000 for a block with a 60M gas limit. It's checked after execution, to report errors in the transactions first.

And at the end, the computed state root has to match the one in the header.
