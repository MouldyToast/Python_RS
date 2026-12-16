class DatabaseRollbackException(RuntimeError):
    def __init__(self, transaction_cause, rollback_cause):
        super().__init__(
            f"Database transaction failed with '{type(transaction_cause).__name__}'. "
            f"Rollback also failed with '{type(rollback_cause).__name__}'."
        )
        self.rollback_cause = rollback_cause
