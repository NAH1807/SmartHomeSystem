  class Motion {
  int id;
  int deviceId;
  bool enabled;
  int holdTime;
  int cooldownTime;
  Map<int, bool> motionRelay;
  Map<int, String> motionSensors;
  

  Motion({
    required this.id,
    required this.deviceId,
    required this.enabled,
    required this.holdTime, 
    required this.cooldownTime,
    this.motionRelay = const {},
    this.motionSensors = const {},
  });

  factory Motion.fromJson(Map<String, dynamic> json) {
    return Motion(
      id: json['id'],
      deviceId: json['device_id'],
      enabled: _toBool(json['enabled']),
      holdTime: json['hold_seconds'],
      cooldownTime: json['cooldown_seconds'],
      motionRelay: _parseMotionRelay(json['motion_relay']),
      motionSensors: _parseMotionSensors(json['motion_sensors']),
    );
  }

  bool get isEnabled => enabled;
  int get holdSeconds => holdTime;
  int get cooldownSeconds => cooldownTime;

  static bool _toBool(dynamic value) {
    if (value is bool) {
      return value;
    }
    if (value is int) {
      return value == 1;
    }
    if (value is String) {
      return value == 'true';
    }
    return false;
  }

  static Map<int, bool> _parseMotionRelay(dynamic value) {
    if (value is! Map) return {};
    return value.map((key, enabled) => MapEntry(
          int.tryParse(key.toString()) ?? 0,
          _toBool(enabled),
        ))..remove(0);
  }

  static Map<int, String> _parseMotionSensors(dynamic value) {
    if (value is! Map) return {};
    return value.map((key, sensor) => MapEntry(
          int.tryParse(key.toString()) ?? 0,
          sensor?.toString() ?? '',
        ))..remove(0);
  }



  Motion copyWith({
    int? id,
    int? deviceId,
    bool? enabled,
    int? holdTime,
    int? cooldownTime,
    Map<int, bool>? motionRelay,
    Map<int, String>? motionSensors,
  }) {
    return Motion(
      id: id ?? this.id,
      deviceId: deviceId ?? this.deviceId,
      enabled: enabled ?? this.enabled,
      holdTime: holdTime ?? this.holdTime,
      cooldownTime: cooldownTime ?? this.cooldownTime,
      motionRelay: motionRelay ?? this.motionRelay,
      motionSensors: motionSensors ?? this.motionSensors,
    );
  }
}
