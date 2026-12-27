# 星汀演练社｜系统异常处置（虚构）

值班台连续两次显示 Timeout 时，先暂停自动重试，记录出现时段和受影响的队列。若只有一台终端报告 timeout，先用另一台演练终端查看同一队列，避免重复提交。

若多台终端均无法取件，将事件登记为服务中断。值班员在演练看板标注影响范围，通知客服暂停承诺完成时间。每隔十分钟更新一次进展，直到积压开始下降。

Recovery checklist: submit one demo job, confirm exactly one receipt, then resume the queue. If the receipt is missing, keep the queue paused.

恢复后比对积压总数与已处理数。两轮检查均无新增失败时，记录恢复时间，由下一班复核后关闭事件。
