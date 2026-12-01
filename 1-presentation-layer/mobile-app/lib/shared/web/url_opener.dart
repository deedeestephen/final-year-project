import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

/// Opens a web page in the phone's browser. A provider so tests can replace it.
abstract interface class UrlOpener {
  /// Returns false when the address is not a web address or cannot be opened.
  Future<bool> open(String url);
}

class PhoneUrlOpener implements UrlOpener {
  const PhoneUrlOpener();

  @override
  Future<bool> open(String url) async {
    final uri = Uri.tryParse(url);
    if (uri == null || !(uri.isScheme('https') || uri.isScheme('http'))) {
      return false;
    }
    try {
      return await launchUrl(uri, mode: LaunchMode.externalApplication);
    } on Object {
      return false;
    }
  }
}

final urlOpenerProvider = Provider<UrlOpener>((ref) => const PhoneUrlOpener());
