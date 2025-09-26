import time
import json
import hashlib
import uuid
from dataclasses import dataclass, asdict
from typing import List, Dict, Any
import streamlit as st

CHAIN_FILE = "chain.json"
DIFFICULTY = 3
balances = {}

@dataclass
class Transaction:
    product_id: str
    from_role: str
    to_role: str
    location: str
    timestamp: float
    notes: str = ""
    coins: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

@dataclass
class Block:
    index: int
    timestamp: float
    transactions: List[Dict[str, Any]]
    previous_hash: str
    nonce: int
    hash: str

    def to_dict(self):
        return {
            "index": self.index,
            "timestamp": self.timestamp,
            "transactions": self.transactions,
            "previous_hash": self.previous_hash,
            "nonce": self.nonce,
            "hash": self.hash,
        }

class Blockchain:
    def __init__(self, difficulty: int = DIFFICULTY):
        self.difficulty = difficulty
        self.chain: List[Block] = []
        self.current_transactions: List[Dict[str, Any]] = []
        self.load_chain()

    def new_transaction(self, tx: Transaction) -> int:
        self.current_transactions.append(tx.to_dict())
        return self.last_block.index + 1 if self.chain else 0

    @staticmethod
    def hash_block(index, timestamp, transactions, previous_hash, nonce) -> str:
        block_string = json.dumps({
            "index": index,
            "timestamp": timestamp,
            "transactions": transactions,
            "previous_hash": previous_hash,
            "nonce": nonce
        }, sort_keys=True).encode()
        return hashlib.sha256(block_string).hexdigest()

    def mine_block(self) -> Block:
        index = self.last_block.index + 1 if self.chain else 0
        timestamp = time.time()
        transactions = self.current_transactions.copy()
        previous_hash = self.last_block.hash if self.chain else "0" * 64
        nonce = 0
        prefix = "0" * self.difficulty

        while True:
            hash_val = self.hash_block(index, timestamp, transactions, previous_hash, nonce)
            if hash_val.startswith(prefix):
                break
            nonce += 1

        block = Block(index=index, timestamp=timestamp, transactions=transactions,
                      previous_hash=previous_hash, nonce=nonce, hash=hash_val)
        self.chain.append(block)
        self.current_transactions = []
        self.save_chain()

        for tx in transactions:
            if tx["coins"] > 0:
                balances[tx["from_role"]] = balances.get(tx["from_role"], 0) - tx["coins"]
                balances[tx["to_role"]] = balances.get(tx["to_role"], 0) + tx["coins"]

        return block

    @property
    def last_block(self) -> Block:
        return self.chain[-1] if self.chain else None

    def to_dict(self):
        return [b.to_dict() for b in self.chain]

    def save_chain(self):
        with open(CHAIN_FILE, "w") as f:
            json.dump(self.to_dict(), f, indent=2)

    def load_chain(self):
        try:
            with open(CHAIN_FILE, "r") as f:
                data = json.load(f)
                self.chain = [Block(**b) for b in data]
        except (FileNotFoundError, json.JSONDecodeError):
            genesis_block = Block(index=0, timestamp=time.time(), transactions=[],
                                  previous_hash="0" * 64, nonce=0,
                                  hash=self.hash_block(0, time.time(), [], "0" * 64, 0))
            self.chain = [genesis_block]
            self.save_chain()

    def get_history_for_product(self, product_id: str) -> List[Dict[str, Any]]:
        history = []
        for block in self.chain:
            for tx in block.transactions:
                if tx.get("product_id") == product_id:
                    history.append({
                        "block_index": block.index,
                        "block_hash": block.hash,
                        "timestamp": tx.get("timestamp"),
                        "from_role": tx.get("from_role"),
                        "to_role": tx.get("to_role"),
                        "location": tx.get("location"),
                        "notes": tx.get("notes"),
                        "coins": tx.get("coins", 0)
                    })
        history.sort(key=lambda x: x["timestamp"])
        return history

blockchain = Blockchain()

st.title("📚 Classroom Blockchain with Coins")

with st.form("add_txn"):
    st.subheader("Add a Transaction and Mine")
    product_id = st.text_input("Product ID", value=str(uuid.uuid4())[:8])
    from_role = st.text_input("From Role", "Teacher")
    to_role = st.text_input("To Role", "Student")
    location = st.text_input("Location", "Classroom")
    notes = st.text_input("Notes", "Answered correctly")
    coins = st.number_input("Coins to Transfer", min_value=0, value=1)
    submit = st.form_submit_button("Add & Mine")

    if submit:
        tx = Transaction(product_id, from_role, to_role, location, time.time(), notes, coins)
        blockchain.new_transaction(tx)
        block = blockchain.mine_block()
        st.success(f"Transaction mined into Block #{block.index}")

st.subheader("Lookup Product History")
lookup_id = st.text_input("Enter Product ID to Lookup")
if lookup_id:
    history = blockchain.get_history_for_product(lookup_id)
    if history:
        for h in history:
            st.write(f"Block {h.get('block_index')} | From: {h.get('from_role')} → To: {h.get('to_role')} | Location: {h.get('location')} | Notes: {h.get('notes')} | Coins: {h.get('coins')} | Time: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(h['timestamp']))}")
    else:
        st.warning("No records found")

st.subheader("🏆 Leaderboard")
leaderboard = sorted(balances.items(), key=lambda x: x[1], reverse=True)
for role, balance in leaderboard:
    st.write(f"{role}: {balance} coins")

st.subheader("Full Blockchain")
st.json(blockchain.to_dict())
