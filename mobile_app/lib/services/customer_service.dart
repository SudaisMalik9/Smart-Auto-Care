import 'api_config.dart';
import 'api_service.dart';

class CustomerService {
  // Get the logged-in customer's profile.
  static Future<Map<String, dynamic>> getCustomerProfile() async {
    final response = await ApiService.get(ApiConfig.customerProfile);

    return Map<String, dynamic>.from(response);
  }

  // Update editable customer profile information.
  static Future<Map<String, dynamic>> updateCustomerProfile({
    String? phone,
    String? address,
    String? city,
  }) async {
    final data = <String, dynamic>{};

    if (phone != null) data['phone'] = phone;
    if (address != null) data['address'] = address;
    if (city != null) data['city'] = city;

    final response = await ApiService.patch(ApiConfig.customerProfile, data);

    return Map<String, dynamic>.from(response);
  }

  // Get vehicles belonging to the logged-in customer.
  static Future<List<Map<String, dynamic>>> getVehicles() async {
    final response = await ApiService.get(ApiConfig.customerVehicles);
    final dynamic data = response is Map && response['results'] is List
        ? response['results']
        : response;

    if (data is! List) {
      throw Exception('Invalid vehicles response from server.');
    }

    return data
        .map((vehicle) => Map<String, dynamic>.from(vehicle as Map))
        .toList();
  }

  // Add a vehicle to the logged-in customer's account.
  static Future<Map<String, dynamic>> addVehicle({
    required String make,
    required String model,
    required int year,
    required String registrationNumber,
    required String color,
    required String fuelType,
    required String transmission,
    String vehicleType = 'CAR',
    int currentMileage = 0,
  }) async {
    final response = await ApiService.post(ApiConfig.customerVehicles, {
      'make': make,
      'model': model,
      'year': year,
      'registration_number': registrationNumber,
      'vehicle_type': vehicleType.toUpperCase(),
      'current_mileage': currentMileage < 0 ? 0 : currentMileage,
      'color': color,
      'fuel_type': fuelType.toUpperCase(),
      'transmission': transmission.toUpperCase(),
    });

    return Map<String, dynamic>.from(response);
  }

  // Update an existing vehicle belonging to the logged-in customer.
  static Future<Map<String, dynamic>> updateVehicle(
    int vehicleId, {
    String? make,
    String? model,
    int? year,
    String? registrationNumber,
    String? vehicleType,
    int? currentMileage,
    String? color,
    String? fuelType,
    String? transmission,
    String? nickname,
    String? notes,
  }) async {
    final data = <String, dynamic>{
      'make': ?make,
      'model': ?model,
      'year': ?year,
      'registration_number': ?registrationNumber,
      if (vehicleType != null) 'vehicle_type': vehicleType.toUpperCase(),
      if (currentMileage != null)
        'current_mileage': currentMileage < 0 ? 0 : currentMileage,
      'color': ?color,
      if (fuelType != null) 'fuel_type': fuelType.toUpperCase(),
      if (transmission != null) 'transmission': transmission.toUpperCase(),
      'nickname': ?nickname,
      'notes': ?notes,
    };

    final response = await ApiService.patch(
      '${ApiConfig.customerVehicles}$vehicleId/',
      data,
    );

    return Map<String, dynamic>.from(response);
  }

  // Remove a vehicle from the logged-in customer's account.
  static Future<void> deleteVehicle(int vehicleId) async {
    await ApiService.delete('${ApiConfig.customerVehicles}$vehicleId/delete/');
  }

  // List service / oil-change records for a vehicle.
  static Future<List<Map<String, dynamic>>> getVehicleServiceRecords(
    int vehicleId, {
    String? serviceType,
  }) async {
    final baseUrl = '${ApiConfig.customerVehicles}$vehicleId/service-records/';
    final uri = serviceType != null && serviceType.isNotEmpty
        ? Uri.parse(baseUrl)
              .replace(queryParameters: {'service_type': serviceType})
        : Uri.parse(baseUrl);
    final response = await ApiService.get(uri.toString());
    final dynamic data = response is Map && response['results'] is List
        ? response['results']
        : response;
    if (data is! List) {
      throw Exception('Invalid service records response from server.');
    }
    return data.map((e) => Map<String, dynamic>.from(e as Map)).toList();
  }

  // Create a vehicle service / oil-change record.
  static Future<Map<String, dynamic>> createVehicleServiceRecord(
    int vehicleId,
    Map<String, dynamic> payload,
  ) async {
    final response = await ApiService.post(
      '${ApiConfig.customerVehicles}$vehicleId/service-records/',
      payload,
    );
    return Map<String, dynamic>.from(response as Map);
  }

  // Update an existing vehicle service record.
  static Future<Map<String, dynamic>> updateServiceRecord(
    int recordId,
    Map<String, dynamic> payload,
  ) async {
    final response = await ApiService.patch(
      '${ApiConfig.baseUrl}customers/service-records/$recordId/',
      payload,
    );
    return Map<String, dynamic>.from(response as Map);
  }

  // Delete an existing vehicle service record.
  static Future<void> deleteServiceRecord(int recordId) async {
    await ApiService.delete(
      '${ApiConfig.baseUrl}customers/service-records/$recordId/',
    );
  }
}
