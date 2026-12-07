; Run: z3 transfer.smt2
; ERC-20 single transfer model. A successful call returns true and
; debits then credits the same storage mapping. No fees, hooks or minting.
(set-logic QF_AUFBV)
(define-sort Address () (_ BitVec 160))
(define-sort Word () (_ BitVec 256))
(declare-const balances (Array Address Word))
(declare-const sender Address)
(declare-const recipient Address)
(declare-const amount Word)
(define-fun zero () Word (_ bv0 256))
(define-fun debit () (Array Address Word)
  (store balances sender (bvsub (select balances sender) amount)))
(define-fun credited () Word (bvadd (select debit recipient) amount))
(define-fun after () (Array Address Word) (store debit recipient credited))
; Sufficient funds and no credit overflow.
(assert (bvule amount (select balances sender)))
(assert (bvuge credited (select debit recipient)))
(push)
; Non-vacuity: there exists a nonzero successful self-transfer.
(assert (= sender recipient))
(assert (bvugt amount zero))
(check-sat)
(pop)
(push)
; Can any self-transfer change the mapping?
(assert (= sender recipient))
(assert (distinct balances after))
(check-sat)
(pop)
(push)
; Can a zero transfer between any two addresses change the mapping?
(assert (= amount zero))
(assert (distinct balances after))
(check-sat)
(pop)
