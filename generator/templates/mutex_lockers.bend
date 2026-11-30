# Each handle keeps the actual native specialization and a concrete mutex type.
# Ownership: the current scope owns the locker, which retains its source mutex.
def QMutexLocker.new(mutex: Maybe<&2, QMutex>) -> Action(QMutexLocker):
  QMutexLocker.new__QMutex(mutex)

# Ownership: the current scope owns the locker, which retains its source mutex.
def QRecursiveMutexLocker.new(mutex: Maybe<&2, QRecursiveMutex>) -> Action(QRecursiveMutexLocker):
  QMutexLocker.new__QRecursiveMutex(mutex)
