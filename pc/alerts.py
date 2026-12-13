"""Prediction-only hysteresis; missing/invalid results do not clear an alert."""
from collections import deque


class Alert:
    def __init__(self):self.reset()
    def reset(self):self.recent=deque(maxlen=5);self.healthy=0;self.active=False
    def update(self,class_index):
        if class_index not in range(4):raise ValueError('Class must be 0..3')
        self.recent.append(class_index!=0)
        self.healthy=self.healthy+1 if class_index==0 else 0
        if sum(self.recent)>=3:self.active=True
        if self.healthy>=5:self.active=False
        return self.active
