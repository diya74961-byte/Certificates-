import streamlit as st
import hashlib
import json
import time
from dataclasses import dataclass
from typing import List, Dict, Any
import os

@dataclass
class CertificateTx:
    student_name: str
    course: str
    issued_at: float
    issuer: str = "University"
    cert_id: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "student_name": self.student_name,
            "course": self.course,
            "issued_at": self.issued_at,
            "issuer": self.issuer,
            "cert_id": self.cert_id,
        }

class Block:
    def __init__(self, index: int, transactions: List[CertificateTx], timestamp: float, previous_hash: str = ""):
        self.index = index
        self.transactions = transactions
        self.timestamp = timestamp
        self.previous_hash = previous_hash
        self.nonce = 0
        self.hash = self.calculate_hash()

    def calculate_hash(self) -> str:
        tx_str = json.dumps([tx.to_dict() for tx in self.transactions], sort_keys=True)
        to_hash = f"{self.index}{self.previous_hash}{self.timestamp}{tx_str}{self.nonce}"
        return hashlib.sha256(to_hash.encode()).hexdigest()

    def mine(self, difficulty: int):
        target = '0' * difficulty
        while not self.hash.startswith(target):
            self.nonce += 1
            self.hash = self.calculate_hash()

class Blockchain:
    def __init__(self, difficulty: int = 3):
        self.chain: List[Block] = []
        self.pending_transactions: List[CertificateTx] = []
        self.difficulty = difficulty
        self.create_genesis_block()

    def create_genesis_block(self):
        if len(self.chain) == 0:
            genesis = Block(0, [], time.time(), "0")
            genesis.hash = genesis.calculate_hash()
            self.chain.append(genesis)

    @property
    def latest_block(self) -> Block:
        return self.chain[-1]

    def add_transaction(self, tx: CertificateTx):
        tx.cert_id = hashlib.sha256(f"{tx.student_name}{tx.course}{tx.issued_at}".encode()).hexdigest()
        self.pending_transactions.append(tx)
        return tx.cert_id

    def mine_pending_transactions(self):
        if not self.pending_transactions:
            raise ValueError("No pending transactions to mine")
        new_block = Block(self.latest_block.index + 1, self.pending_transactions.copy(), time.time(), self.latest_block.hash)
        new_block.mine(self.difficulty)
        self.chain.append(new_block)
        self.pending_transactions = []
        return new_block

    def is_chain_valid(self) -> bool:
        for i in range(1, len(self.chain)):
            current = self.chain[i]
            previous = self.chain[i - 1]
            if current.hash != current.calculate_hash():
                return False
            if current.previous_hash != previous.hash:
                return False
        return True

    def find_certificates_by_name(self, name_query: str) -> List[Dict[str, Any]]:
        name_lower = name_query.strip().lower()
        results = []
        for block in self.chain:
            for tx in block.transactions:
                if name_lower in tx.student_name.lower():
                    results.append({
                        "block_index": block.index,
                        "block_hash": block.hash,
                        "previous_hash": block.previous_hash,
                        "timestamp": block.timestamp,
                        "transaction": tx.to_dict(),
                    })
        return results

    def to_dict(self) -> Dict[str, Any]:
        return {
            "difficulty": self.difficulty,
            "chain": [
                {
                    "index": b.index,
                    "transactions": [tx.to_dict() for tx in b.transactions],
                    "timestamp": b.timestamp,
                    "previous_hash": b.previous_hash,
                    "nonce": b.nonce,
                    "hash": b.hash,
                }
                for b in self.chain
            ],
            "pending_transactions": [t.to_dict() for t in self.pending_transactions],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]):
        bc = cls(difficulty=data.get("difficulty", 3))
        bc.chain = []
        for bdata in data.get("chain", []):
            txs = [CertificateTx(**tx) for tx in bdata.get("transactions", [])]
            block = Block(bdata["index"], txs, bdata["timestamp"], bdata["previous_hash"])
            block.nonce = bdata.get("nonce", 0)
            block.hash = bdata.get("hash", block.calculate_hash())
            bc.chain.append(block)
        bc.pending_transactions = [CertificateTx(**t) for t in data.get("pending_transactions", [])]
        return bc

STORAGE_FILE = "blockchain_data.json"

def save_blockchain(bc: Blockchain, filename: str = STORAGE_FILE):
    with open(filename, "w") as f:
        json.dump(bc.to_dict(), f, indent=2)

def load_blockchain(filename: str = STORAGE_FILE) -> Blockchain:
    if os.path.exists(filename):
        with open(filename, "r") as f:
            data = json.load(f)
            return Blockchain.from_dict(data)
    return Blockchain()

st.set_page_config(page_title="Certificate Blockchain", layout="wide")
st.title("🎓 Blockchain-based Student Certificate Verification")
st.markdown("A small educational blockchain to issue, store, mine, and verify student certificates.")

if "blockchain" not in st.session_state:
    try:
        st.session_state.blockchain = load_blockchain()
    except Exception:
        st.session_state.blockchain = Blockchain()

bc: Blockchain = st.session_state.blockchain

with st.sidebar:
    st.header("Controls")
    difficulty = st.slider("Mining difficulty (leading zeros)", 1, 5, value=bc.difficulty)
    if difficulty != bc.difficulty:
        bc.difficulty = difficulty

    if st.button("Save blockchain to disk"):
        save_blockchain(bc)
        st.success(f"Blockchain saved to {STORAGE_FILE}.")

    if st.button("Force validate chain"):
        valid = bc.is_chain_valid()
        st.success("Chain is valid ✅" if valid else "Chain is INVALID ❌")

col1, col2 = st.columns([2, 3])

with col1:
    st.subheader("Issue a new certificate")
    with st.form("issue_form"):
        student_name = st.text_input("Student full name")
        course = st.text_input("Course / Program")
        issuer = st.text_input("Issuer", value="University")
        submitted = st.form_submit_button("Create certificate transaction")

    if submitted:
        if not student_name.strip() or not course.strip():
            st.error("Please fill student name and course.")
        else:
            tx = CertificateTx(student_name=student_name.strip(), course=course.strip(), issued_at=time.time(), issuer=issuer.strip())
            cert_id = bc.add_transaction(tx)
            save_blockchain(bc)
            st.success(f"Certificate transaction added. ID: `{cert_id}`")

    if st.button("Mine pending transactions"):
        try:
            new_block = bc.mine_pending_transactions()
            save_blockchain(bc)
            st.success(f"Mined block #{new_block.index} with hash `{new_block.hash}`")
        except ValueError as e:
            st.warning(str(e))

    st.subheader("Search certificate")
    query = st.text_input("Search by student name")
    if st.button("Search"):
        if query.strip():
            results = bc.find_certificates_by_name(query)
            if results:
                for r in results:
                    with st.expander(f"Block {r['block_index']} — {r['transaction']['student_name']}"):
                        st.json(r)
            else:
                st.warning("No certificates found.")

with col2:
    st.subheader("Blockchain Explorer")
    for block in reversed(bc.chain):
        with st.expander(f"Block #{block.index} — Hash: {block.hash[:12]}..."):
            st.json(block.__dict__)

st.caption("How it works: create a certificate, mine it into a block, then search to verify.")

save_blockchain(bc)
