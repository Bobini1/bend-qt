# Ownership: the current scope owns the locker, which retains its source mutex.
def QRecursiveMutexLocker.new(mutex: Maybe<&2, QRecursiveMutex>) -> Action(QRecursiveMutexLocker):
  @RECURSIVE_CONSTRUCTOR@(mutex)
