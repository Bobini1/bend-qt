# Each handle keeps the actual native specialization and a concrete mutex type.
# Ownership: the current scope owns the locker, which retains its source mutex.
def QMutexLocker.new(mutex: QMutex) -> Action(QMutexLocker):
  QMutexLocker.new__QMutex(mutex)

# Ownership: the current scope owns the locker, which retains its source mutex.
def QRecursiveMutexLocker.new(mutex: QRecursiveMutex) -> Action(QRecursiveMutexLocker):
  QMutexLocker.new__QRecursiveMutex(mutex)
